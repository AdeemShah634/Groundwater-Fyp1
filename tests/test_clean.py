import json

import pandas as pd
import pytest

from core import clean, config

ROWS = len(config.DISTRICT_NAMES) * len(clean.expected_months())
SQUARE = [[66, 28], [67, 28], [67, 29], [66, 29], [66, 28]]
CROSSED = [[66, 28], [67, 29], [67, 28], [66, 29], [66, 28]]
FAR_AWAY = [[10, 50], [11, 50], [11, 51], [10, 51], [10, 50]]


def made_up_table(value_column, count_column, count):
    rows = pd.MultiIndex.from_product([config.DISTRICT_NAMES, clean.expected_months()], names=["district", "month"])
    return rows.to_frame(index=False).assign(gaul2_code=1, **{value_column: 10.0, count_column: count})


def groundwater(days=30):
    return made_up_table("gws_mm", "days_in_data", days)


def rainfall():
    return made_up_table("rain_mm", "pentads_in_data", 6)


def write_map(path, ring=SQUARE, names=config.DISTRICT_NAMES, crs="CRS84"):
    path.write_text(json.dumps({"type": "FeatureCollection", "crs": crs, "features": [
        {"type": "Feature", "properties": {"district": name, "gaul2_code": 1},
         "geometry": {"type": "Polygon", "coordinates": [ring]}} for name in names]}))
    return path


def test_real_raw_files_are_unchanged():
    update = config.SATELLITE_DIR
    assert clean.ensure_checksums(create_if_missing=False) == 6
    assert clean.ensure_checksums(update, update / "CHECKSUMS.txt", create_if_missing=False) == 4


def test_real_files_are_complete():
    storage, rain = clean.load_monthly(config.GROUNDWATER_CSV), clean.load_monthly(config.RAINFALL_CSV)
    clean.validate_monthly(storage, "gws_mm", "days_in_data")
    clean.validate_monthly(rain, "rain_mm", "pentads_in_data")
    clean.validate_boundaries()
    clean.check_demand_files()
    joined = clean.build_combined(storage, rain)
    assert len(joined) == ROWS
    assert set(joined["gws_flag"]) == set(joined["rain_flag"]) == {"ok"}
    pd.testing.assert_frame_equal(joined, pd.read_csv(config.COMBINED_CSV), check_dtype=False, check_exact=True)
    names = joined.groupby("district_id")["district"].first()
    assert names.to_dict() == dict(enumerate(config.DISTRICT_NAMES, start=1))


def test_saved_values_equal_raw_values():
    saved = pd.read_csv(config.COMBINED_CSV, dtype=str)
    for path, column in ((config.GROUNDWATER_CSV, "gws_mm"), (config.RAINFALL_CSV, "rain_mm")):
        raw = pd.read_csv(path, dtype=str).sort_values(["district", "month"], ignore_index=True)
        columns = ["district", "month", column]
        assert saved[columns].equals(raw[columns])


@pytest.mark.parametrize("change, problem", [
    (lambda folder: (folder / "a.csv").write_text("1,3"), "changed: a.csv"),
    (lambda folder: (folder / "a.csv").unlink(), "missing: a.csv"),
    (lambda folder: (folder / "c.csv").write_text("new"), "not recorded: c.csv"),
])
def test_checksums_catch_any_change(tmp_path, change, problem):
    for name in ("a.csv", "b.csv"):
        (tmp_path / name).write_text("1,2")
    checksums = tmp_path / "CHECKSUMS.txt"
    clean.ensure_checksums(tmp_path, checksums)
    assert clean.ensure_checksums(tmp_path, checksums) == 2
    change(tmp_path)
    with pytest.raises(clean.DataValidationError, match=problem):
        clean.ensure_checksums(tmp_path, checksums)


def test_missing_list_stops_the_run(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHECKSUMS_FILE", tmp_path / "CHECKSUMS.txt")
    with pytest.raises(clean.DataValidationError, match="CHECKSUMS.txt is missing"):
        clean.run_cleaning()


@pytest.mark.parametrize("damage, problem", [
    (lambda table: table.rename(columns={"gws_mm": "storage"}), "columns"),
    (lambda table: table.replace("Quetta", "Queta"), "Queta"),
    (lambda table: pd.concat([table, table.iloc[[0]]]), "1 duplicate"),
    (lambda table: table.iloc[1:], "1 rows missing"),
])
def test_damaged_table_is_refused(damage, problem):
    clean.validate_monthly(groundwater(), "gws_mm", "days_in_data")
    with pytest.raises(clean.DataValidationError, match=problem):
        clean.validate_monthly(damage(groundwater()), "gws_mm", "days_in_data")


@pytest.mark.parametrize("days, flag", [(24, "incomplete"), (25, "ok")])
def test_incomplete_month_is_flagged(days, flag):
    assert set(clean.build_combined(groundwater(days), rainfall())["gws_flag"]) == {flag}


def test_bad_values_flagged_not_changed():
    rain = rainfall()
    rain.loc[0, "rain_mm"] = -1.0
    rain.loc[1, "rain_mm"] = None
    joined = clean.build_combined(groundwater(), rain)
    assert joined["rain_flag"].tolist()[:3] == ["invalid", "missing", "ok"]
    assert joined["rain_mm"][0] == -1.0 and pd.isna(joined["rain_mm"][1])


def test_grace_gap_is_marked():
    joined = clean.build_combined(groundwater(), rainfall())
    gap = joined.loc[joined["grace_gap"] == 1, "month"]
    assert (gap.min(), gap.max(), gap.nunique()) == ("2017-07", "2018-05", 11)


def test_incomplete_month_stops_pipeline():
    joined = clean.build_combined(groundwater(), rainfall())
    clean.check_usable(joined)
    joined.loc[joined["month"] == "2010-01", "rain_flag"] = "incomplete"
    with pytest.raises(clean.DataValidationError, match="35 rows in 2010-01"):
        clean.check_usable(joined)


@pytest.mark.parametrize("damage, problem", [
    ({"ring": CROSSED}, "broken shape"),
    ({"ring": FAR_AWAY}, "outside Balochistan"),
    ({"crs": "EPSG:3857"}, "coordinate system"),
    ({"names": config.DISTRICT_NAMES[:-1]}, "Ziarat"),
])
def test_damaged_map_is_refused(tmp_path, damage, problem):
    clean.validate_boundaries(write_map(tmp_path / "map.geojson"))
    with pytest.raises(clean.DataValidationError, match=problem):
        clean.validate_boundaries(write_map(tmp_path / "map.geojson", **damage))


def test_wrong_census_total_is_refused(tmp_path):
    population = pd.read_csv(config.POPULATION_CSV)
    population.loc[0, "population_2023"] += 1
    population.to_csv(tmp_path / "population.csv", index=False)
    with pytest.raises(clean.DataValidationError, match="population total"):
        clean.check_demand_files(population_csv=tmp_path / "population.csv")

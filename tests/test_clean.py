"""Tests for core/clean.py: small made-up tables prove each check catches its problem, then the real files."""

import datetime
import json

import pandas as pd
import pytest
from shapely.geometry import MultiPolygon, Polygon
from shapely.wkt import loads as load_wkt

from core import clean, config

MONTHS = pd.period_range(config.FIRST_MONTH, config.LAST_MONTH, freq="M").astype(str)


def monthly_table(value_column, value=10.0):
    """Return a correct v2 table for every district and month."""
    index = pd.MultiIndex.from_product([config.DISTRICT_NAMES, MONTHS], names=["district", "month"])
    return index.to_frame(index=False).assign(**{value_column: value})


def v3_table(value_column, completeness_column, completeness):
    """Return a correct v3 table with the given completeness count."""
    return monthly_table(value_column).assign(gaul2_code=1, **{completeness_column: completeness})


def write_square_geojson(path, coordinates=None, crs=None, names=config.DISTRICT_NAMES):
    """Write one small square per district to a GeoJSON file; return its path."""
    ring = coordinates or [[66, 28], [67, 28], [67, 29], [66, 29], [66, 28]]
    geojson = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"district": name},
         "geometry": {"type": "Polygon", "coordinates": [ring]}} for name in names]}
    if crs:
        geojson["crs"] = crs
    path.write_text(json.dumps(geojson), encoding="utf-8")
    return path


# --- Structure checks stop the run ---

def test_correct_v2_and_v3_tables_are_recognised():
    assert clean.validate_monthly(monthly_table("gws_mm"), "gws_mm", "days_in_data") == "v2"
    assert clean.validate_monthly(v3_table("gws_mm", "days_in_data", 30), "gws_mm", "days_in_data") == "v3"


def test_wrong_column_is_rejected():
    table = monthly_table("gws_mm").rename(columns={"gws_mm": "storage"})
    with pytest.raises(clean.DataValidationError, match="Unexpected columns"):
        clean.validate_monthly(table, "gws_mm", "days_in_data")


def test_wrong_district_name_is_rejected():
    table = monthly_table("gws_mm")
    table["district"] = table["district"].replace("Quetta", "Queta")
    with pytest.raises(clean.DataValidationError, match="Queta"):
        clean.validate_monthly(table, "gws_mm", "days_in_data")


def test_duplicate_row_is_rejected():
    table = monthly_table("gws_mm")
    with pytest.raises(clean.DataValidationError, match="1 duplicate"):
        clean.validate_monthly(pd.concat([table, table.iloc[[0]]]), "gws_mm", "days_in_data")


def test_missing_month_is_rejected():
    table = monthly_table("gws_mm")
    table = table[~((table["district"] == "Quetta") & (table["month"] == "2010-01"))]
    with pytest.raises(clean.DataValidationError, match="1 expected rows absent"):
        clean.validate_monthly(table, "gws_mm", "days_in_data")


# --- Value problems are flagged, and the values stay as they are ---

def test_v2_flags_only_the_newest_month_as_unverified():
    flags = clean.build_flags(monthly_table("gws_mm"), "gws_mm", "days_in_data", 25)
    table = monthly_table("gws_mm").assign(flag=flags)
    assert set(table.loc[table["month"] == config.LAST_MONTH, "flag"]) == {config.FLAG_UNVERIFIED}
    assert set(table.loc[table["month"] != config.LAST_MONTH, "flag"]) == {config.FLAG_OK}


@pytest.mark.parametrize("count, expected", [(24, config.FLAG_INCOMPLETE), (25, config.FLAG_OK)])
def test_v3_uses_the_completeness_column(count, expected):
    table = v3_table("gws_mm", "days_in_data", count)
    assert set(clean.build_flags(table, "gws_mm", "days_in_data", 25)) == {expected}


def test_negative_and_empty_values_are_flagged_but_kept():
    table = monthly_table("rain_mm")
    table.loc[0, "rain_mm"] = -1.0
    table.loc[1, "rain_mm"] = float("nan")
    flags = clean.build_flags(table, "rain_mm", "pentads_in_data", 6)
    assert flags[0] == config.FLAG_INVALID
    assert flags[1] == config.FLAG_MISSING
    assert table.loc[0, "rain_mm"] == -1.0
    assert len(table) == len(flags)


# --- Combined table ---

def test_combined_table_shape_ids_and_gap():
    combined = clean.build_combined(monthly_table("gws_mm"), monthly_table("rain_mm"))
    assert list(combined.columns) == clean.COMBINED_COLUMNS
    assert len(combined) == len(config.DISTRICT_NAMES) * len(MONTHS)
    assert combined.iloc[0][["district_id", "district", "month"]].tolist() == [1, "Awaran", config.FIRST_MONTH]
    assert combined.iloc[-1][["district_id", "district", "month"]].tolist() == [35, "Ziarat", config.LAST_MONTH]
    gap_months = combined.loc[combined["grace_gap"] == 1, "month"]
    assert gap_months.min() == "2017-07"
    assert gap_months.max() == "2018-05"
    assert gap_months.nunique() == 11


# --- Fingerprints ---

@pytest.fixture
def raw_folder(tmp_path):
    """Make a small raw folder with checksums already recorded; return (folder, checksums file)."""
    raw = tmp_path / "raw"
    (raw / "pbs_sources").mkdir(parents=True)
    (raw / "a.csv").write_text("one", encoding="utf-8")
    (raw / "pbs_sources" / "b.pdf").write_text("two", encoding="utf-8")
    checksums = raw / "CHECKSUMS.txt"
    assert clean.ensure_checksums(raw, checksums) == 2
    return raw, checksums


def test_checksums_pass_when_nothing_changed(raw_folder):
    raw, checksums = raw_folder
    before = checksums.read_bytes()
    assert clean.ensure_checksums(raw, checksums) == 2
    assert checksums.read_bytes() == before


@pytest.mark.parametrize("change, message", [
    (lambda raw: (raw / "a.csv").write_text("One", encoding="utf-8"), "changed: a.csv"),
    (lambda raw: (raw / "a.csv").unlink(), "missing: a.csv"),
    (lambda raw: (raw / "c.csv").write_text("new", encoding="utf-8"), "not recorded: c.csv"),
])
def test_checksums_catch_any_change(raw_folder, change, message):
    raw, checksums = raw_folder
    change(raw)
    with pytest.raises(clean.DataValidationError, match=message):
        clean.ensure_checksums(raw, checksums)


# --- Boundaries ---

def test_correct_boundaries_pass(tmp_path):
    result = clean.validate_boundaries(write_square_geojson(tmp_path / "map.geojson"))
    assert result == {"version": "v2", "features": 35, "geometry_types": {"Polygon": 35}}


def test_self_crossing_shape_is_rejected(tmp_path):
    bowtie = [[66, 28], [67, 29], [67, 28], [66, 29], [66, 28]]
    with pytest.raises(clean.DataValidationError, match="invalid shape"):
        clean.validate_boundaries(write_square_geojson(tmp_path / "map.geojson", coordinates=bowtie))


def test_coordinates_outside_balochistan_are_rejected(tmp_path):
    far_away = [[10, 50], [11, 50], [11, 51], [10, 51], [10, 50]]
    with pytest.raises(clean.DataValidationError, match="outside Balochistan"):
        clean.validate_boundaries(write_square_geojson(tmp_path / "map.geojson", coordinates=far_away))


def test_wrong_coordinate_system_is_rejected(tmp_path):
    crs = {"type": "name", "properties": {"name": "EPSG:3857"}}
    with pytest.raises(clean.DataValidationError, match="coordinate system"):
        clean.validate_boundaries(write_square_geojson(tmp_path / "map.geojson", crs=crs))


def test_missing_district_in_map_is_rejected(tmp_path):
    with pytest.raises(clean.DataValidationError, match="Ziarat"):
        clean.validate_boundaries(write_square_geojson(tmp_path / "map.geojson", names=config.DISTRICT_NAMES[:-1]))


# --- The real files ---

@pytest.fixture(scope="module")
def real_data():
    """Load the real raw files once; return (groundwater, rainfall, combined)."""
    groundwater = clean.load_monthly(config.GROUNDWATER_CSV)
    rainfall = clean.load_monthly(config.RAINFALL_CSV)
    return groundwater, rainfall, clean.build_combined(groundwater, rainfall)


def test_real_files_pass_every_check(real_data):
    groundwater, rainfall, _ = real_data
    version = "v2" if config.SATELLITE_DIR == config.RAW_DIR else "v3"  # A saved update (step A4) holds v3 files
    assert clean.validate_monthly(groundwater, "gws_mm", "days_in_data") == version
    assert clean.validate_monthly(rainfall, "rain_mm", "pentads_in_data") == version
    assert clean.validate_boundaries()["geometry_types"] == {"Polygon": 32, "MultiPolygon": 3}
    assert clean.check_demand_files()["population_total"] == 14_894_402


def test_saved_values_are_the_exact_raw_text():
    # Read everything as text, so the comparison does not depend on how numbers are parsed.
    saved = pd.read_csv(config.COMBINED_CSV, dtype=str)
    for raw_path, column in ((config.GROUNDWATER_CSV, "gws_mm"), (config.RAINFALL_CSV, "rain_mm")):
        raw = pd.read_csv(raw_path, dtype=str).sort_values(["district", "month"], ignore_index=True)
        assert saved[column].tolist() == raw[column].tolist()


def test_real_combined_counts(real_data):
    _, _, combined = real_data
    rows = len(config.DISTRICT_NAMES) * len(MONTHS)
    # v2 files cannot prove their newest month is whole, so its 35 rows are "unverified"; v3 files carry the counts
    unverified = len(config.DISTRICT_NAMES) if config.SATELLITE_DIR == config.RAW_DIR else 0
    assert len(combined) == rows
    assert combined["grace_gap"].sum() == 385  # 35 districts x the 11 months between the two GRACE missions
    assert (combined["gws_flag"] == config.FLAG_UNVERIFIED).sum() == unverified
    assert (combined["gws_flag"] == config.FLAG_OK).sum() == rows - unverified


def test_saved_combined_file_matches_the_calculation(real_data):
    _, _, combined = real_data
    saved = pd.read_csv(config.COMBINED_CSV, dtype={"month": str})
    pd.testing.assert_frame_equal(saved, combined, check_dtype=False, check_exact=True)


def test_real_raw_files_match_their_checksums():
    assert clean.ensure_checksums() == 9


# --- Mixed versions and PBS totals ---

def test_mixed_versions_are_rejected():
    assert clean.check_same_version(["v2", "v2", "v2"]) == "v2"
    with pytest.raises(clean.DataValidationError, match="must not be mixed"):
        clean.check_same_version(["v2", "v3", "v2"])


def test_wrong_population_total_is_rejected(tmp_path):
    population = pd.read_csv(config.POPULATION_CSV)
    population.loc[0, "population_2023"] += 1
    changed_file = tmp_path / "population.csv"
    population.to_csv(changed_file, index=False)
    with pytest.raises(clean.DataValidationError, match="population total"):
        clean.check_demand_files(population_csv=changed_file)


# --- Preparing rows for the database ---

def test_polygon_becomes_multipolygon_with_the_same_shape():
    square = Polygon([(66, 28), (67, 28), (67, 29), (66, 29)])
    converted = clean.to_multipolygon(square)
    assert isinstance(converted, MultiPolygon)
    assert converted.equals(square)


def test_multipolygon_is_left_unchanged():
    shapes = MultiPolygon([Polygon([(66, 28), (67, 28), (67, 29)]), Polygon([(68, 28), (69, 28), (69, 29)])])
    assert clean.to_multipolygon(shapes) is shapes


def test_real_district_rows_are_in_id_order_and_all_multipolygons():
    rows = clean.build_district_rows()
    assert [row["district_id"] for row in rows] == list(range(1, 36))
    assert [row["name"] for row in rows] == list(config.DISTRICT_NAMES)
    assert all(load_wkt(row["geometry_wkt"]).geom_type == "MultiPolygon" for row in rows)
    codes = [row["gaul_code"] for row in rows]
    if config.SATELLITE_DIR == config.RAW_DIR:
        assert codes == [None] * len(rows)  # v2 files hold no codes
    else:
        assert all(codes) and len(set(codes)) == len(rows)  # v3 files: one different code per district


def test_gaul_code_is_kept_when_a_v3_file_has_one(tmp_path):
    ring = [[66, 28], [67, 28], [67, 29], [66, 29], [66, 28]]
    path = tmp_path / "v3.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [{
        "type": "Feature", "properties": {"district": "Quetta", "gaul2_code": 12345},
        "geometry": {"type": "Polygon", "coordinates": [ring]}}]}), encoding="utf-8")
    assert clean.build_district_rows(path)[0]["gaul_code"] == "12345"


def test_split_combined_gives_each_table_its_own_columns_and_real_dates():
    groundwater, rainfall = clean.split_combined()
    assert list(groundwater.columns) == ["district_id", "month", "gws_mm", "grace_gap", "quality_flag"]
    assert list(rainfall.columns) == ["district_id", "month", "rain_mm", "quality_flag"]
    assert groundwater["month"].iloc[0] == datetime.date(2003, 2, 1)


# --- Part 7: saved satellite updates and whole months ---

def test_saved_updates_have_their_own_checksums(raw_folder):
    raw, checksums = raw_folder
    update = raw / config.SATELLITE_UPDATES_DIR.name / "2026-08"
    update.mkdir(parents=True)
    (update / "new.csv").write_text("three", encoding="utf-8")
    assert clean.ensure_checksums(raw, checksums) == 2  # The update is not part of the main fingerprints
    with pytest.raises(clean.DataValidationError, match="is missing"):
        clean.ensure_checksums(update, update / "CHECKSUMS.txt", create_if_missing=False)
    assert clean.ensure_checksums(update, update / "CHECKSUMS.txt") == 1  # Written once, when the update is saved
    assert clean.ensure_checksums(update, update / "CHECKSUMS.txt", create_if_missing=False) == 1


def test_months_after_the_v2_files_are_accepted_only_when_expected():
    months = pd.period_range(config.FIRST_MONTH, "2026-08", freq="M").astype(str)
    index = pd.MultiIndex.from_product([config.DISTRICT_NAMES, months], names=["district", "month"])
    table = index.to_frame(index=False).assign(gaul2_code=1, gws_mm=10.0, days_in_data=30)
    assert clean.validate_monthly(table, "gws_mm", "days_in_data", last_month="2026-08") == "v3"
    with pytest.raises(clean.DataValidationError, match="105 rows outside the expected months"):
        clean.validate_monthly(table, "gws_mm", "days_in_data", last_month="2026-05")


def test_whole_months_pass_the_usable_check():
    combined = clean.build_combined(monthly_table("gws_mm"), monthly_table("rain_mm"))
    clean.check_usable(combined)  # The v2 newest month is unverified, which does not stop the pipeline


@pytest.mark.parametrize("flag", config.UNUSABLE_FLAGS)
def test_a_month_that_is_not_whole_stops_the_pipeline(flag):
    combined = clean.build_combined(monthly_table("gws_mm"), monthly_table("rain_mm"))
    combined.loc[combined["month"] == "2010-01", "rain_flag"] = flag
    with pytest.raises(clean.DataValidationError, match=f"35 rows in 2010-01 are flagged {flag}"):
        clean.check_usable(combined)


def test_report_explains_completeness_for_each_version():
    assert config.FLAG_UNVERIFIED in clean.completeness_lines("v2")[0]
    assert config.FLAG_INCOMPLETE in clean.completeness_lines("v3")[0]
    assert "02_extract_earthengine_30plus.js" in clean.method_line("v2")
    assert "update_satellite_data.py" in clean.method_line("v3")

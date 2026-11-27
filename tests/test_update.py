"""Tests for scripts/update_satellite_data.py. A stand-in replaces Earth Engine, so no test needs the internet.

Each test builds a small project in a temporary folder whose v2 files end in 2026-05, as the real ones do.
"""

import json
import re

import pandas as pd
import pytest

from core import clean, config
from scripts import update_satellite_data as update

NEWEST_DATES = ["2026-08-31", "2026-09-26"]  # Groundwater complete to August, rainfall to September


def fake_rows(kind, last_month, change=0.0, count=None):
    """Return rows as Earth Engine sends them, for every district and month up to last_month."""
    source = update.SOURCES[kind]
    count = count or (30 if kind == update.GROUNDWATER else config.PENTADS_PER_MONTH)
    months = pd.period_range(config.FIRST_MONTH, last_month, freq="M").astype(str)
    return [{"district": name, "gaul2_code": number, "month": month, source["value"]: 400.0 + number + change,
             source["count"]: count}
            for number, name in enumerate(config.DISTRICT_NAMES, start=1) for month in months]


def fake_features():
    """Return one small square per district inside Balochistan, as Earth Engine sends them (with extra keys)."""
    def square(left):
        return [[[left, 28.0], [left + 0.1, 28.0], [left + 0.1, 28.1], [left, 28.1], [left, 28.0]]]
    return [{"type": "Feature", "id": str(number), "properties": {"district": name, "gaul2_code": number},
             "geometry": {"type": "Polygon", "geodesic": False, "coordinates": square(61 + 0.2 * number)}}
            for number, name in enumerate(config.DISTRICT_NAMES, start=1)]


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Make a small project whose v2 files end in 2026-05, with a stand-in for Earth Engine and for the pipeline.
    Returns what the stand-ins were asked to do."""
    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    for kind, source in update.SOURCES.items():
        v2_columns = ["district", "month", source["value"]]
        pd.DataFrame(fake_rows(kind, "2026-05"))[v2_columns].to_csv(raw / source["file"], index=False)
    v2_shapes = update.boundaries_geojson(fake_features())
    for feature in v2_shapes["features"]:
        del feature["properties"]["gaul2_code"]  # v2 files hold no codes
    (raw / config.DISTRICTS_GEOJSON.name).write_text(json.dumps(v2_shapes), encoding="utf-8")

    for name, value in {"PROJECT_ROOT": tmp_path, "RAW_DIR": raw, "SATELLITE_UPDATES_DIR": raw / "satellite_updates",
                        "SATELLITE_DIR": raw, "LAST_MONTH": "2026-05",
                        "GROUNDWATER_CSV": raw / config.GROUNDWATER_CSV.name,
                        "RAINFALL_CSV": raw / config.RAINFALL_CSV.name,
                        "DISTRICTS_GEOJSON": raw / config.DISTRICTS_GEOJSON.name,
                        "UPDATE_REPORT": tmp_path / "update-report.md"}.items():
        monkeypatch.setattr(config, name, value)
    monkeypatch.setattr(config, "env_setting", lambda name, env_file=None: "test-project")

    asked = {"connect": [], "fetch": [], "pipeline": 0}
    monkeypatch.setattr(update, "connect", lambda project_name: asked["connect"].append(project_name))
    monkeypatch.setattr(update, "newest_dates", lambda: NEWEST_DATES)
    monkeypatch.setattr(update, "fetch_monthly",
                        lambda kind, last_month: asked["fetch"].append((kind, last_month)) or fake_rows(kind, last_month))
    monkeypatch.setattr(update, "fetch_boundaries", fake_features)
    monkeypatch.setattr(update, "run_pipeline_process", lambda: asked.update(pipeline=asked["pipeline"] + 1))
    return asked


def v2_bytes():
    """Return the bytes of the three v2 files in use, to prove an update never changes them."""
    return [path.read_bytes() for path in (config.GROUNDWATER_CSV, config.RAINFALL_CSV, config.DISTRICTS_GEOJSON)]


# --- Working with the answers ---

@pytest.mark.parametrize("newest_daily_image, newest_pentad, expected", [
    ("2026-08-31", "2026-09-26", "2026-08"),  # Groundwater is the later of the two to arrive
    ("2026-08-30", "2026-09-26", "2026-07"),  # August still lacks its last day
    ("2026-09-30", "2026-09-21", "2026-08"),  # September still lacks its pentad starting on the 26th
    ("2026-09-30", "2026-09-26", "2026-09"),
    ("2028-02-29", "2028-02-26", "2028-02"),  # A leap-year February ends on the 29th
])
def test_newest_complete_month(newest_daily_image, newest_pentad, expected):
    assert update.newest_complete_month(newest_daily_image, newest_pentad) == expected


def test_months_are_requested_a_year_at_a_time():
    chunks = update.month_chunks("2003-02", "2026-08", 12)
    assert chunks[0] == ("2003-02", 12)
    assert chunks[-1] == ("2026-02", 7)
    assert sum(count for _, count in chunks) == 283


def test_downloaded_rows_become_a_v3_table():
    rows = fake_rows(update.RAINFALL, "2026-08")[::-1]  # Earth Engine's order is not relied on
    table = update.monthly_table(rows, update.RAINFALL)
    assert list(table.columns) == ["district", "gaul2_code", "month", "rain_mm", "pentads_in_data"]
    assert table.iloc[0][["district", "month"]].tolist() == ["Awaran", config.FIRST_MONTH]
    assert clean.validate_monthly(table, "rain_mm", "pentads_in_data", last_month="2026-08") == "v3"


def test_boundaries_keep_only_district_code_and_shape():
    collection = update.boundaries_geojson(fake_features()[::-1])
    first = collection["features"][0]
    assert first["properties"] == {"district": "Awaran", "gaul2_code": 1}
    assert set(first["geometry"]) == {"type", "coordinates"}


def test_a_district_that_is_not_a_polygon_stops_the_update():
    features = fake_features()
    features[3]["geometry"] = {"type": "GeometryCollection", "geometries": []}
    with pytest.raises(update.UpdateError, match="Chaman: Earth Engine returned a GeometryCollection"):
        update.boundaries_geojson(features)


def test_the_earth_engine_script_uses_the_same_method():
    # The .js script (for the Code Editor) and this Python script are two routes to the same files. Numbers cannot be
    # shared between the two languages, so this test keeps them equal.
    script = (config.PROJECT_ROOT / "earthengine" / "extract_balochistan_gee_v3_latest.js").read_text(
        encoding="utf-8")
    assert re.search(rf"var GW_SCALE\s*=\s*{config.EE_GROUNDWATER_SCALE_M};", script)
    assert re.search(rf"var RAIN_SCALE\s*=\s*{config.EE_RAINFALL_SCALE_M};", script)
    assert script.count(f"tileScale: {config.EE_TILE_SCALE}") == 2
    assert f"ee.ErrorMargin({config.EE_DISSOLVE_ERROR_MARGIN_M})" in script
    for setting in (config.EE_GROUNDWATER_COLLECTION, config.EE_GROUNDWATER_BAND, config.EE_RAINFALL_COLLECTION,
                    config.EE_RAINFALL_BAND, config.EE_DISTRICTS_COLLECTION, config.EE_COUNTRY,
                    *config.EE_PROVINCE_NAMES):
        assert f"'{setting}'" in script


# --- The whole update, with the stand-in ---

def test_check_downloads_and_compares_but_saves_nothing(project):
    before = v2_bytes()
    record = update.update(check_only=True)
    assert not config.SATELLITE_UPDATES_DIR.exists()
    assert project["pipeline"] == 0
    assert v2_bytes() == before
    groundwater = record["comparison"]["groundwater"]
    assert (groundwater["shared_rows"], groundwater["new_rows"], groundwater["rows_differing"]) == (9800, 105, 0)
    assert record["comparison"]["boundaries"]["largest_shape_change_percent"] == 0
    report = config.UPDATE_REPORT.read_text(encoding="utf-8")
    assert "Check only" in report
    assert "| Newest month complete in both | 2026-08 |" in report


def test_a_newer_month_is_saved_as_a_new_copy_and_the_pipeline_runs(project):
    before = v2_bytes()
    record = update.update()
    folder = config.SATELLITE_UPDATES_DIR / "2026-08"
    assert record["last_month"] == "2026-08"
    assert sorted(path.name for path in folder.iterdir()) == sorted([
        config.CHECKSUMS_FILE.name, config.UPDATE_RECORD_NAME, config.GROUNDWATER_CSV.name, config.RAINFALL_CSV.name,
        config.DISTRICTS_GEOJSON.name])
    assert clean.ensure_checksums(folder, folder / config.CHECKSUMS_FILE.name, create_if_missing=False) == 4
    assert config.newest_saved_update(config.SATELLITE_UPDATES_DIR) == folder  # The next run will use this copy
    assert json.loads((folder / config.UPDATE_RECORD_NAME).read_text(encoding="utf-8"))["last_month"] == "2026-08"
    assert project["connect"] == ["test-project"]
    assert project["fetch"] == [(update.GROUNDWATER, "2026-08"), (update.RAINFALL, "2026-08")]
    assert project["pipeline"] == 1
    assert v2_bytes() == before  # The copy in use is never changed
    assert clean.ensure_checksums(config.RAW_DIR, config.RAW_DIR / "CHECKSUMS.txt") == 3  # Its own files only


def test_nothing_newer_means_nothing_is_downloaded(project, monkeypatch):
    monkeypatch.setattr(update, "newest_dates", lambda: ["2026-05-31", "2026-06-11"])
    assert update.update() is None
    assert project["fetch"] == []
    assert project["pipeline"] == 0
    assert not config.SATELLITE_UPDATES_DIR.exists()


def test_differences_from_the_files_in_use_are_counted(project, monkeypatch):
    monkeypatch.setattr(update, "fetch_monthly", lambda kind, last_month: fake_rows(kind, last_month, change=0.5))
    comparison = update.update(check_only=True)["comparison"]
    assert comparison["groundwater"]["rows_differing"] == 9800
    assert comparison["groundwater"]["largest_difference_mm"] == pytest.approx(0.5)


def test_a_month_that_is_not_whole_is_never_saved(project, monkeypatch):
    def rows_with_a_short_month(kind, last_month):
        rows = fake_rows(kind, last_month)
        if kind == update.RAINFALL:
            for row in rows:
                if row["month"] == last_month:
                    row["pentads_in_data"] = 5
        return rows

    monkeypatch.setattr(update, "fetch_monthly", rows_with_a_short_month)
    with pytest.raises(clean.DataValidationError, match="rows in 2026-08 are flagged incomplete"):
        update.update()
    assert not config.SATELLITE_UPDATES_DIR.exists()
    assert project["pipeline"] == 0


def test_a_missing_project_setting_says_what_to_do(project, monkeypatch):
    monkeypatch.setattr(config, "env_setting", lambda name, env_file=None: None)
    with pytest.raises(update.UpdateError, match="EE_PROJECT is not set in .env"):
        update.update(check_only=True)
    assert project["connect"] == []


def test_a_saved_update_is_never_overwritten(project):
    (config.SATELLITE_UPDATES_DIR / "2026-08").mkdir(parents=True)
    with pytest.raises(update.UpdateError, match="a saved update is never changed"):
        update.update()
    assert project["pipeline"] == 0

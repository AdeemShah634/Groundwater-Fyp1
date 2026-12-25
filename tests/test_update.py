# Tests the update script with made-up downloads. Nothing is asked from Earth Engine.

import json
import re

import pandas as pd
import pytest

from core import clean, config
from scripts import update_satellite_data as update


def made_up_months(kind, last_month):
    source = update.SOURCES[kind]
    count = 30 if kind == update.GROUNDWATER else 6
    months = pd.period_range("2003-02", last_month, freq="M").astype(str)
    return [{"district": name, "gaul2_code": code, "month": month, source["value"]: 400.0 + code,
             source["count"]: count} for code, name in enumerate(config.DISTRICT_NAMES, start=1) for month in months]


def made_up_shapes():
    def square(left):
        return [[[left, 28.0], [left + 0.1, 28.0], [left + 0.1, 28.1], [left, 28.1], [left, 28.0]]]

    return [{"type": "Feature", "properties": {"district": name, "gaul2_code": code},
             "geometry": {"type": "Polygon", "coordinates": square(61 + 0.2 * code)}}
            for code, name in enumerate(config.DISTRICT_NAMES, start=1)]


# A small project whose files end in May 2026, while Earth Engine already has August 2026.
@pytest.fixture
def pipeline_runs(tmp_path, monkeypatch):
    updates = tmp_path / "data" / "raw" / "satellite_updates"
    current = updates / "2026-05"
    update.write_set(current, *(update.monthly_table(made_up_months(kind, "2026-05"), kind) for kind in update.SOURCES),
                     update.boundaries_geojson(made_up_shapes()))
    for name, value in {"PROJECT_ROOT": tmp_path, "SATELLITE_UPDATES_DIR": updates, "SATELLITE_DIR": current,
                        "LAST_MONTH": "2026-05", "GROUNDWATER_CSV": current / config.GROUNDWATER_CSV.name,
                        "RAINFALL_CSV": current / config.RAINFALL_CSV.name,
                        "DISTRICTS_GEOJSON": current / config.DISTRICTS_GEOJSON.name}.items():
        monkeypatch.setattr(config, name, value)
    runs = []
    monkeypatch.setattr(config, "env_setting", lambda name: "made-up-project")
    monkeypatch.setattr(update, "connect", lambda project: None)
    monkeypatch.setattr(update, "newest_dates", lambda: ["2026-08-31", "2026-09-26"])
    monkeypatch.setattr(update, "fetch_monthly", made_up_months)
    monkeypatch.setattr(update, "fetch_boundaries", made_up_shapes)
    monkeypatch.setattr(update, "run_pipeline_process", lambda: runs.append("run"))
    return runs


def saved_updates():
    return sorted(path.name for path in config.SATELLITE_UPDATES_DIR.iterdir())


@pytest.mark.parametrize("newest_day, newest_rain, month", [
    ("2026-08-31", "2026-09-26", "2026-08"),
    ("2026-08-30", "2026-09-26", "2026-07"),
    ("2026-09-30", "2026-09-21", "2026-08"),
    ("2026-09-30", "2026-09-26", "2026-09"),
    ("2028-02-29", "2028-02-26", "2028-02"),
])
def test_newest_complete_month(newest_day, newest_rain, month):
    assert update.newest_complete_month(newest_day, newest_rain) == month


def test_newer_month_is_saved(pipeline_runs):
    update.update()
    folder = config.SATELLITE_UPDATES_DIR / "2026-08"
    assert saved_updates() == ["2026-05", "2026-08"]
    assert clean.ensure_checksums(folder, folder / "CHECKSUMS.txt", create_if_missing=False) == 4
    assert json.loads((folder / "extraction.json").read_text(encoding="utf-8"))["last_month"] == "2026-08"
    assert pipeline_runs == ["run"]


def test_check_only_saves_nothing(pipeline_runs, caplog):
    caplog.set_level("INFO")
    groundwater = update.update(check_only=True)["comparison"]["groundwater"]
    assert (groundwater["shared_rows"], groundwater["new_rows"], groundwater["rows_differing"]) == (9800, 105, 0)
    assert "105 new rows. 0 of the 9800 old rows differ" in caplog.text
    assert saved_updates() == ["2026-05"]
    assert pipeline_runs == []


def test_no_newer_month_no_download(pipeline_runs, monkeypatch):
    monkeypatch.setattr(update, "newest_dates", lambda: ["2026-05-31", "2026-06-11"])
    monkeypatch.setattr(update, "fetch_monthly", lambda *_: pytest.fail("something was downloaded"))
    assert update.update() is None
    assert pipeline_runs == []


def test_incomplete_month_is_not_saved(pipeline_runs, monkeypatch):
    def five_rain_totals(kind, last_month):
        rows = pd.DataFrame(made_up_months(kind, last_month))
        if kind == update.RAINFALL:
            rows.loc[rows["month"] == last_month, "pentads_in_data"] = 5
        return rows.to_dict("records")

    monkeypatch.setattr(update, "fetch_monthly", five_rain_totals)
    with pytest.raises(clean.DataValidationError, match="35 rows in 2026-08"):
        update.update()
    assert saved_updates() == ["2026-05"]
    assert pipeline_runs == []


def test_saved_update_is_never_overwritten(pipeline_runs):
    (config.SATELLITE_UPDATES_DIR / "2026-08").mkdir()
    with pytest.raises(update.UpdateError, match="already exists"):
        update.update()
    assert pipeline_runs == []


def test_newest_saved_update_is_used(tmp_path):
    for name in ("2026-07", "2026-09", "2026-08", "2026-10-partial"):
        (tmp_path / name).mkdir()
    (tmp_path / "2027-01").write_text("a file, not a folder")
    assert config.newest_saved_update(tmp_path).name == "2026-09"


def test_earth_engine_script_matches():
    script = (config.PROJECT_ROOT / "earthengine" / "extract_balochistan_data.js").read_text(encoding="utf-8")
    assert re.search(rf"GW_SCALE\s*=\s*{config.EE_GROUNDWATER_SCALE_M};", script)
    assert re.search(rf"RAIN_SCALE\s*=\s*{config.EE_RAINFALL_SCALE_M};", script)
    for name in (config.EE_GROUNDWATER_COLLECTION, config.EE_GROUNDWATER_BAND, config.EE_RAINFALL_COLLECTION,
                 config.EE_RAINFALL_BAND, config.EE_DISTRICTS_COLLECTION, *config.EE_PROVINCE_NAMES):
        assert f"'{name}'" in script

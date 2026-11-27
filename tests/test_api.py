"""Tests for the web API (api/main.py). They load the real project files into the test database, so the real data
is never touched, and read it through the API the way the website will.

The database must be running: if these fail to connect, open Docker Desktop and run docker compose up -d.
"""

import datetime
import io
import json
import re
import time
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from api.main import create_app
from core import clean, config, dataset, db, model_choice

DISTRICTS = len(config.DISTRICT_NAMES)
REAL_MONTHS = len(clean.expected_months())
EXAMPLE_ID = config.DISTRICT_NAMES.index(config.EXAMPLE_DISTRICT) + 1
API_FOLDER = Path(__file__).resolve().parent.parent / "api"
EVERY_ADDRESS = ["/api/meta", "/api/districts", "/api/boundaries", "/api/model-accuracy",
                 f"/api/districts/{EXAMPLE_ID}/monthly", f"/api/districts/{EXAMPLE_ID}/forecast",
                 f"/api/districts/{EXAMPLE_ID}/track-record", "/api/dataset", "/api/download/monthly.csv",
                 "/api/download/demand.csv"]


def next_month(month, months_after=1):
    """Take a month 'YYYY-MM'; return the month that many months later, as 'YYYY-MM'."""
    return str(pd.Period(month, "M") + months_after)


def as_date(month):
    """Take a month 'YYYY-MM'; return its first day, the way the database stores months."""
    return datetime.date.fromisoformat(month + "-01")


@pytest.fixture(scope="module")
def test_url():
    """Return the test database's address, built from the real one by changing only the database name."""
    return make_url(db.read_database_url()).set(database=config.TEST_DATABASE_NAME)


@pytest.fixture(scope="module")
def client(test_url):
    """Load the real project files into the test database; give the tests an API that reads it."""
    db.load_database(test_url)
    with TestClient(create_app(test_url)) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def stored(test_url, client):
    """Return the test database's tables as core/db.py reads them, to compare the API's answers with."""
    engine = db.get_engine(test_url)
    with engine.connect() as connection:
        tables = db.stored_rows(connection)
    engine.dispose()
    return tables


# --- What the website needs first ---

def test_meta_describes_the_data_in_the_database(client):
    meta = client.get("/api/meta").json()
    assert (meta["first_month"], meta["last_month"]) == (config.FIRST_MONTH, config.LAST_MONTH)
    assert meta["first_forecast_month"] == next_month(config.LAST_MONTH)
    assert meta["last_forecast_month"] == next_month(config.LAST_MONTH, config.FORECAST_HORIZON_MONTHS)
    assert meta["horizon_months"] == config.FORECAST_HORIZON_MONTHS
    assert meta["model_shown"] == config.MODEL_SHOWN
    assert [model["model"] for model in meta["models"]] == model_choice.MODELS
    assert meta["source_line"] == config.SOURCE_LINE
    assert meta["notes"] == config.USER_NOTES
    assert meta["band_opacity"] == config.CHART_BAND_OPACITY
    assert meta["interval_width"] == config.FORECAST_INTERVAL_WIDTH
    assert {model["model"]: model["marker"] for model in meta["models"]} == config.MODEL_MARKERS
    # The website tells the two forecasting models from the two yardsticks by this flag (step F1)
    assert {model["model"] for model in meta["models"] if not model["is_yardstick"]} == set(config.FORECASTING_MODELS)
    # The model comparison page's plain names, and the Overview's and About page's facts (step F2)
    assert {model["model"]: model["plain_label"] for model in meta["models"]} == config.MODEL_PLAIN_LABELS
    assert meta["datasets"] == list(config.DATASETS)
    assert meta["sources"] == json.loads(json.dumps(config.DATA_SOURCES))


def test_districts_come_in_id_order_with_the_boundary_mismatches_flagged(client):
    districts = client.get("/api/districts").json()
    assert [district["name"] for district in districts] == list(config.DISTRICT_NAMES)
    assert [district["district_id"] for district in districts] == list(range(1, DISTRICTS + 1))
    assert {district["name"] for district in districts if district["boundary_mismatch"]} == set(
        config.BOUNDARY_MISMATCH_DISTRICTS)


def test_boundaries_are_every_district_simplified_and_under_the_size_limit(client):
    response = client.get("/api/boundaries")
    assert response.headers["content-type"] == "application/geo+json"
    assert response.headers["content-encoding"] == "gzip"  # Sent compressed
    assert len(response.content) < config.MAX_BOUNDARIES_KB * 1024  # Even before compression
    features = response.json()["features"]
    assert [feature["properties"]["district_id"] for feature in features] == list(range(1, DISTRICTS + 1))
    assert {feature["geometry"]["type"] for feature in features} == {"MultiPolygon"}
    assert all(set(feature["properties"]) == {"district_id", "name"} for feature in features)
    points = [point for feature in features for polygon in feature["geometry"]["coordinates"]
              for ring in polygon for point in ring]
    assert all(config.MIN_LONGITUDE < x < config.MAX_LONGITUDE and config.MIN_LATITUDE < y < config.MAX_LATITUDE
               for x, y in points)


# --- One district ---

def test_monthly_series_gives_one_districts_stored_values_in_month_order(client, stored):
    series = client.get(f"/api/districts/{EXAMPLE_ID}/monthly").json()
    groundwater = stored["groundwater_monthly"].query("district_id == @EXAMPLE_ID")
    rainfall = stored["rainfall_monthly"].query("district_id == @EXAMPLE_ID")
    stress = stored["stress_monthly"].query("district_id == @EXAMPLE_ID and not is_forecast")
    assert series["months"] == [month.strftime("%Y-%m") for month in groundwater["month"]]
    assert len(series["months"]) == REAL_MONTHS
    assert series["gws_mm"] == groundwater["gws_mm"].tolist()
    assert series["rain_mm"] == rainfall["rain_mm"].tolist()
    assert series["grace_gap"] == (groundwater["grace_gap"] == 1).tolist()
    assert series["gws_flag"] == groundwater["quality_flag"].tolist()
    assert series["on_floor"] == stress["on_floor"].tolist()


def test_forecast_shows_the_model_shown_by_default(client, stored):
    forecast = client.get(f"/api/districts/{EXAMPLE_ID}/forecast").json()
    shown = config.MODEL_SHOWN
    expected = stored["forecasts"].query("district_id == @EXAMPLE_ID and model == @shown")
    assert (forecast["model"], forecast["is_model_shown"]) == (config.MODEL_SHOWN, True)
    assert forecast["trained_until"] == config.LAST_MONTH
    assert forecast["months"][0] == next_month(config.LAST_MONTH)
    assert forecast["horizon_month"] == list(range(1, config.FORECAST_HORIZON_MONTHS + 1))
    assert forecast["yhat_mm"] == expected["yhat_mm"].tolist()
    assert forecast["below_floor"] == expected["below_floor"].tolist()
    assert all(low <= middle <= high for low, middle, high in
               zip(forecast["lower_mm"], forecast["yhat_mm"], forecast["upper_mm"]))
    assert None not in forecast["on_floor"]


@pytest.mark.parametrize("model", [model for model in config.FORECAST_MODELS if model != config.MODEL_SHOWN])
def test_other_models_carry_no_floor_marks_and_a_band_only_if_they_have_one(client, model):
    forecast = client.get(f"/api/districts/{EXAMPLE_ID}/forecast", params={"model": model}).json()
    assert (forecast["model"], forecast["is_model_shown"]) == (model, False)
    assert set(forecast["on_floor"]) == {None}
    assert (None in forecast["lower_mm"]) == (model not in config.MODELS_WITH_BAND)


def test_the_track_record_gives_past_forecasts_of_the_model_shown_beside_what_happened(client, stored):
    record = client.get(f"/api/districts/{EXAMPLE_ID}/track-record").json()
    assert (record["district_id"], record["model"]) == (EXAMPLE_ID, config.MODEL_SHOWN)
    assert [cutoff["origin"] for cutoff in record["cutoffs"]] == list(config.TRACK_RECORD_ORIGINS)
    assert set(config.TRACK_RECORD_ORIGINS) <= set(config.REPORTING_ORIGINS)  # Never a cut-off that chose a setting
    backtest = stored["backtest_results"]
    for cutoff in record["cutoffs"]:
        rows = backtest[(backtest["district_id"] == EXAMPLE_ID) & (backtest["model"] == config.MODEL_SHOWN)
                        & (backtest["origin"] == as_date(cutoff["origin"]))].sort_values("month")
        assert cutoff["months"] == [str(month)[:7] for month in rows["month"]]
        assert cutoff["months"][0] == next_month(cutoff["origin"])
        assert len(cutoff["months"]) == config.FORECAST_HORIZON_MONTHS
        assert cutoff["predicted_mm"] == rows["predicted_mm"].tolist()
        assert cutoff["actual_mm"] == rows["actual_mm"].tolist()
        # The accuracy report's calculation, worked out again here
        misses = rows["predicted_mm"] - rows["actual_mm"]
        assert cutoff["rmse_mm"] == pytest.approx(float((misses ** 2).mean() ** 0.5))
        assert cutoff["coverage_pct"] == pytest.approx(
            100 * float(rows["actual_mm"].between(rows["lower_mm"], rows["upper_mm"]).mean()))


def test_a_track_record_without_a_band_has_no_coverage(client):
    record = client.get(f"/api/districts/{EXAMPLE_ID}/track-record",
                        params={"model": config.MODEL_SEASONAL_NAIVE}).json()
    assert all(cutoff["coverage_pct"] is None and set(cutoff["lower_mm"]) == {None} for cutoff in record["cutoffs"])


def test_districts_that_do_not_exist_are_refused(client):
    assert client.get("/api/districts/0/monthly").status_code == 422  # Ids start at 1
    for path in (f"/api/districts/{DISTRICTS + 1}/monthly", f"/api/districts/{DISTRICTS + 1}/forecast",
                 f"/api/districts/{DISTRICTS + 1}/track-record"):
        response = client.get(path)
        assert response.status_code == 404
        assert f"Ids run from 1 to {DISTRICTS}" in response.json()["detail"]


def test_unknown_models_are_refused(client):
    assert client.get("/api/districts/1/forecast", params={"model": "unknown_model"}).status_code == 422


# --- Models and the dataset ---

def test_model_comparison_is_the_one_core_makes_from_the_stored_backtest(client, stored):
    expected = model_choice.comparison(stored["backtest_results"], stored["model_accuracy"])
    assert client.get("/api/model-accuracy").json() == json.loads(json.dumps(expected))


def test_the_dataset_overview_is_the_one_core_makes_from_the_stored_tables(client, stored):
    answer = client.get("/api/dataset").json()
    districts = client.get("/api/districts").json()
    expected = dataset.district_rows(stored["groundwater_monthly"], stored["rainfall_monthly"], stored["trends"],
                                     stored["demand"], districts)
    assert answer == json.loads(json.dumps(expected))
    assert [row["name"] for row in answer["districts"]] == list(config.DISTRICT_NAMES)
    assert answer["latest_month"] == config.LAST_MONTH
    assert answer["below_long_term"] == sum(row["last_12_months_mm"] < row["long_term_mm"] for row in answer["districts"])
    assert {row["name"] for row in answer["districts"] if row["boundary_mismatch"]} == set(
        config.BOUNDARY_MISMATCH_DISTRICTS)
    assert all(row["quality"]["months"] == REAL_MONTHS for row in answer["districts"])


def test_the_monthly_download_is_every_stored_month_as_csv(client, stored):
    response = client.get("/api/download/monthly.csv")
    assert response.headers["content-type"].startswith("text/csv")
    assert f'filename="{config.DOWNLOAD_NAMES["monthly"]}"' in response.headers["content-disposition"]
    table = pd.read_csv(io.StringIO(response.text))
    assert list(table.columns) == dataset.MONTHLY_COLUMNS
    assert len(table) == DISTRICTS * REAL_MONTHS
    groundwater = stored["groundwater_monthly"].sort_values(["district_id", "month"])
    assert table["gws_mm"].tolist() == pytest.approx(groundwater["gws_mm"].tolist())
    assert table["month"].tolist() == [month.strftime("%Y-%m") for month in groundwater["month"]]
    assert set(table["district"]) == set(config.DISTRICT_NAMES)


def test_the_demand_download_is_the_stored_demand_table_as_csv(client, stored):
    response = client.get("/api/download/demand.csv")
    assert f'filename="{config.DOWNLOAD_NAMES["demand"]}"' in response.headers["content-disposition"]
    table = pd.read_csv(io.StringIO(response.text))
    assert list(table.columns) == dataset.DEMAND_COLUMNS
    assert table["district"].tolist() == list(config.DISTRICT_NAMES)
    assert table["tubewells_total"].tolist() == stored["demand"].sort_values("district_id")["tubewells_total"].tolist()


# --- Speed, freshness and failure ---

def test_every_answer_comes_within_the_time_target(client):
    for address in EVERY_ADDRESS:
        client.get(address)  # The first request may build a cached answer
        started = time.perf_counter()
        assert client.get(address).status_code == 200
        assert (time.perf_counter() - started) * 1000 < config.API_RESPONSE_TARGET_MS, address


def test_cached_answers_are_renewed_after_a_new_pipeline_run(client, test_url):
    before = client.get("/api/meta").json()["last_run"]
    now = datetime.datetime.now(datetime.timezone.utc)
    db.record_run({"started_at": now, "finished_at": now, "data_last_month": as_date(config.LAST_MONTH),
                   "status": config.RUN_SUCCESS, "notes": "test: the API notices a new run"}, test_url)
    after = client.get("/api/meta").json()["last_run"]
    assert after["run_id"] != (before or {}).get("run_id")
    assert after["data_last_month"] == config.LAST_MONTH


def test_a_database_that_cannot_be_reached_gives_503_with_what_to_do():
    unreachable = "postgresql+psycopg://nobody:nothing@127.0.0.1:1/nothing"
    with TestClient(create_app(unreachable, warm_cache=False)) as offline:
        response = offline.get("/api/districts")
    assert response.status_code == 503
    assert "docker compose up -d --wait" in response.json()["detail"]


def test_the_documentation_lists_every_address(client):
    assert client.get("/", follow_redirects=False).headers["location"] == "/docs"
    paths = client.get("/openapi.json").json()["paths"]
    assert {re.sub(r"\?.*", "", address).replace(f"/{EXAMPLE_ID}/", "/{district_id}/")
            for address in EVERY_ADDRESS} == set(paths)


# --- CLAUDE.md rules ---

def test_the_api_holds_no_sql_and_reads_only_through_core():
    for path in API_FOLDER.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"\b(SELECT|INSERT|UPDATE|DELETE|CREATE)\b", source), path.name
        core_imports = {name.strip() for line in re.findall(r"^from core import (.+)$", source, re.MULTILINE)
                        for name in line.split(",")}
        # Never forecast or evaluate: no fitting. dataset only reads stored tables (step F2)
        assert core_imports <= {"config", "dataset", "db", "model_choice"}, path.name
        assert set(re.findall(r"^from (sqlalchemy\S*) import", source, re.MULTILINE)) <= {"sqlalchemy.exc"}, path.name


def test_notes_for_users_keep_the_honesty_rules():
    for note in config.USER_NOTES.values():
        assert not re.search(r"\bAI\b", note)
        assert "caused by" not in note.lower()
    assert "not the depth to the water table" in config.USER_NOTES["stored_water"]

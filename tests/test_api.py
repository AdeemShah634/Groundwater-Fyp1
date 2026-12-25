import datetime
import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from core import analysis, clean, config, db, model_choice

QUETTA = 28
ADDRESSES = {"/api/meta", "/api/districts", "/api/boundaries", "/api/districts/{district_id}/monthly",
             "/api/districts/{district_id}/forecast", "/api/model-accuracy", "/api/dataset",
             "/api/download/monthly.csv", "/api/download/demand.csv"}


@pytest.fixture(scope="module")
def client(database_url):
    db.load_database(database_url)
    with TestClient(create_app(database_url)) as test_client:
        yield test_client


def test_nine_addresses_answer(client):
    assert set(client.get("/openapi.json").json()["paths"]) == ADDRESSES
    for address in ADDRESSES:
        assert client.get(address.format(district_id=QUETTA)).status_code == 200, address


def test_meta_describes_the_data(client):
    meta = client.get("/api/meta").json()
    assert (meta["first_month"], meta["last_month"], meta["horizon_months"]) == ("2003-02", config.LAST_MONTH, 60)
    assert [model["model"] for model in meta["models"]] == ["arima", "prophet", "seasonal_naive"]
    assert [model["is_model_shown"] for model in meta["models"]] == [True, False, False]
    assert [model["is_yardstick"] for model in meta["models"]] == [False, False, True]


def test_districts_and_map_are_complete(client):
    districts = client.get("/api/districts").json()
    shapes = client.get("/api/boundaries").json()["features"]
    expected = list(enumerate(config.DISTRICT_NAMES, start=1))
    assert [(district["district_id"], district["name"]) for district in districts] == expected
    assert [(shape["properties"]["district_id"], shape["properties"]["name"]) for shape in shapes] == expected
    assert all(district["gaul_code"] and district["area_km2"] > 0 for district in districts)


def test_monthly_values_equal_the_file(client):
    series = client.get(f"/api/districts/{QUETTA}/monthly").json()
    file = pd.read_csv(config.COMBINED_CSV).query("district_id == @QUETTA")
    assert series["months"] == file["month"].tolist()
    assert series["gws_mm"] == file["gws_mm"].tolist()
    assert series["rain_mm"] == file["rain_mm"].tolist()
    assert series["grace_gap"] == (file["grace_gap"] == 1).tolist()
    assert series["on_floor"] == (file["gws_mm"] - file["gws_mm"].min() <= 0.5).tolist()


@pytest.mark.parametrize("model", config.FORECAST_MODELS)
def test_forecasts_equal_the_file(client, model):
    address = f"/api/districts/{QUETTA}/forecast"
    series = client.get(address, params={"model": model}).json()
    file = pd.read_csv(config.FORECAST_CSV).query("district_id == @QUETTA and model == @model")
    assert series["months"] == file["month"].tolist()
    assert series["below_floor"] == file["below_floor"].tolist()
    for column in ("yhat_mm", "lower_mm", "upper_mm"):
        assert series[column] == [None if pd.isna(value) else value for value in file[column]]
    if model == "arima":
        assert client.get(address).json() == series


@pytest.mark.parametrize("district_id", [36, 0, -1])
@pytest.mark.parametrize("series", ["monthly", "forecast"])
def test_unknown_district_404(client, series, district_id):
    answer = client.get(f"/api/districts/{district_id}/{series}")
    assert answer.status_code == 404
    assert "1 to 35" in answer.json()["detail"]


def test_unknown_model_422(client):
    assert client.get(f"/api/districts/{QUETTA}/forecast", params={"model": "other"}).status_code == 422


def test_accuracy_equals_new_calculation(client):
    expected = model_choice.comparison(clean.build_backtest_rows(), clean.build_accuracy_rows())
    assert client.get("/api/model-accuracy").json() == expected


def test_dataset_equals_the_files(client):
    answer = client.get("/api/dataset").json()
    storage = pd.read_csv(config.COMBINED_CSV).pivot(index="month", columns="district", values="gws_mm")
    demand = pd.read_csv(config.DEMAND_CSV).set_index("district")
    trends = analysis.build_trend_rows(*clean.split_combined()).query("variable == 'groundwater'")
    assert [row["name"] for row in answer["districts"]] == list(config.DISTRICT_NAMES)
    for row, slope in zip(answer["districts"], trends["sen_slope_mm_per_year"]):
        values, figures = storage[row["name"]], demand.loc[row["name"]]
        assert (row["latest_mm"], row["floor_mm"]) == (values.iloc[-1], values.min())
        assert row["trend"]["sen_slope_mm_per_year"] == slope
        assert row["quality"] == {"months": len(values), "missing_groundwater": 0, "missing_rainfall": 0}
        assert row["demand"] == {"population_2023": figures["population_2023"],
                                 "tubewells_total": figures["tubewells_total"],
                                 "tubewells_estimated": row["name"] == "Sohbatpur"}
    assert answer["below_long_term"] == sum(row["difference_mm"] < 0 for row in answer["districts"])


def test_downloads_equal_the_files(client):
    monthly = client.get("/api/download/monthly.csv").text
    assert monthly == config.COMBINED_CSV.read_text(encoding="utf-8")
    demand = pd.read_csv(io.StringIO(client.get("/api/download/demand.csv").text))
    file = pd.read_csv(config.DEMAND_CSV)
    columns = demand.columns.drop("district_id")
    pd.testing.assert_frame_equal(demand[columns], file[columns], check_dtype=False)


def test_new_run_clears_old_answers(client, database_url):
    client.get("/api/meta")
    cache = client.app.state.cache
    before = cache.run_id
    now = datetime.datetime.now(datetime.timezone.utc)
    db.record_run({"started_at": now, "finished_at": now, "status": "success", "notes": "test",
                   "data_last_month": datetime.date.fromisoformat(f"{config.LAST_MONTH}-01")}, database_url)
    client.get("/api/meta")
    assert cache.run_id != before
    assert list(cache.answers) == ["meta"]


def test_database_off_gives_503():
    app = create_app("postgresql+psycopg://nobody:nothing@127.0.0.1:1/nothing", warm_cache=False)
    with TestClient(app) as offline:
        assert offline.get("/api/districts").status_code == 503

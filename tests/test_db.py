# Tests that the database holds the same values as the files.

import datetime

import pandas as pd
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from core import analysis, clean, config, db


@pytest.fixture(scope="module")
def summary(database_url):
    return db.load_database(database_url)


@pytest.fixture
def connection(database_url, summary):
    engine = db.get_engine(database_url)
    with engine.connect() as open_connection:
        yield open_connection
    engine.dispose()


# Compares every value of a database table with the file, without rounding.
def assert_same(stored, file):
    stored = stored[file.columns].copy()
    for column in {"month", "origin", "trained_until"} & set(stored.columns):
        stored[column] = stored[column].astype(str).str[:7]
    pd.testing.assert_frame_equal(stored, file, check_dtype=False, check_exact=True)


def test_real_database_is_not_used(database_url):
    assert database_url.database == "groundwater_test"
    assert make_url(db.read_database_url()).database != "groundwater_test"


def test_row_counts_and_shapes(summary):
    assert summary["groundwater_rows"] == summary["rainfall_rows"] == 35 * len(clean.expected_months())
    assert summary["forecast_rows"] == 35 * 3 * 60
    assert summary["districts"] == summary["valid_shapes"] == summary["valid_simplified_shapes"] == 35
    assert summary["total_area_km2"] == pytest.approx(346_510, rel=0.005)
    assert summary["largest_area_change_percent"] < 0.5


@pytest.mark.parametrize("table, value, flag", [(db.groundwater_monthly, "gws_mm", "gws_flag"),
                                                (db.rainfall_monthly, "rain_mm", "rain_flag")])
def test_monthly_values_equal_the_file(connection, table, value, flag):
    file = pd.read_csv(config.COMBINED_CSV)[["district_id", "month", value, flag]]
    assert_same(db.read_monthly(connection, table).rename(columns={"quality_flag": flag}), file)


def test_demand_equals_the_file(connection):
    file = pd.read_csv(config.DEMAND_CSV)
    file["district_id"] = file["district"].map(clean.district_ids())
    assert_same(db.read_demand(connection), file[clean.DEMAND_COLUMNS])


def test_trends_equal_new_calculation(connection):
    expected = analysis.build_trend_rows(*clean.split_combined())
    pd.testing.assert_frame_equal(db.read_trends(connection), expected)


@pytest.mark.parametrize("read, path", [(db.read_forecasts, config.FORECAST_CSV),
                                        (db.read_backtest_results, config.BACKTEST_CSV),
                                        (db.read_model_accuracy, config.ACCURACY_CSV)])
def test_results_equal_the_files(connection, read, path):
    assert_same(read(connection), pd.read_csv(path))


# District 1 already has this month, and there is no district 99.
@pytest.mark.parametrize("district_id", [1, 99])
def test_bad_rows_are_refused(connection, district_id):
    row = pd.DataFrame([{"district_id": district_id, "month": datetime.date(2003, 2, 1), "rain_mm": 1.0,
                         "quality_flag": "ok"}])
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.rainfall_monthly, row)


def test_failed_load_keeps_old_data(database_url, connection, summary, tmp_path):
    pd.read_csv(config.COMBINED_CSV).iloc[1:].to_csv(tmp_path / "short.csv", index=False)
    with pytest.raises(clean.DataValidationError, match="was not changed"):
        db.load_database(database_url, combined_csv=tmp_path / "short.csv")
    assert db.database_summary(connection) == summary


@pytest.mark.parametrize("argument, path, column, change, problem", [
    ("forecast_csv", config.FORECAST_CSV, "trained_until", lambda month: "2026-04", "do not start after"),
    ("forecast_csv", config.FORECAST_CSV, "below_floor", lambda flag: not flag, "1 forecast rows"),
    ("backtest_csv", config.BACKTEST_CSV, "actual_mm", lambda value: value + 1, "1 backtest rows"),
])
def test_outdated_results_are_refused(database_url, tmp_path, argument, path, column, change, problem):
    rows = pd.read_csv(path)
    rows.loc[0, column] = change(rows.loc[0, column])
    rows.to_csv(tmp_path / path.name, index=False)
    with pytest.raises(clean.DataValidationError, match=problem):
        db.load_database(database_url, **{argument: tmp_path / path.name})


def test_second_load_changes_nothing(database_url, connection, summary):
    before = db.read_latest_run(connection)
    connection.rollback()
    db.load_database(database_url, run={"started_at": datetime.datetime.now(datetime.timezone.utc), "notes": "test"})
    after = db.read_latest_run(connection)
    assert after["data_last_month"] == config.LAST_MONTH
    assert after != before
    assert db.database_summary(connection) == summary


def test_unreachable_database_is_reported():
    with pytest.raises(db.DatabaseUnavailableError, match="docker compose up"):
        db.check_connection("postgresql+psycopg://nobody:nothing@127.0.0.1:1/nothing")

"""Tests for core/db.py. They use a separate test database, so the real data is never touched.

The database must be running: if these fail to connect, open Docker Desktop and run docker compose up -d.
"""

import csv
import datetime

import pandas as pd
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from core import analysis, clean, config, db, risk_index, stress

EXPECTED_ROWS = len(config.DISTRICT_NAMES) * len(clean.expected_months())  # 9,940 from step A4; 9,800 with v2
GRACE_GAP_ROWS = 385
TREND_ROWS = 105  # 35 districts x 3 measures
EVIDENCE_TEST_ROWS = 8  # 4 tests + test 1 again without 8 districts + 3 for the geography check
FORECAST_ROWS = 8_400  # 35 districts x 4 models x 60 months
BACKTEST_ROWS = 75_600  # 35 districts x 4 models x 9 cut-offs x 60 months
ACCURACY_ROWS = 1_400  # 35 districts x 4 models x 5 horizon years x 2 kinds of cut-off
STRESS_FORECAST_ROWS = 2_100  # 35 districts x 60 future months of the model shown
STRESS_ROWS = EXPECTED_ROWS + STRESS_FORECAST_ROWS
RISK_ROWS = 35


@pytest.fixture(scope="module")
def test_url():
    """Return the test database's address, built from the real one by changing only the database name."""
    return make_url(db.read_database_url()).set(database=config.TEST_DATABASE_NAME)


@pytest.fixture(scope="module")
def summary(test_url):
    """Load the real project files into the test database; return the load's summary."""
    return db.load_database(test_url)


@pytest.fixture
def connection(test_url, summary):
    """Give a test a connection to the loaded test database, and undo anything the test writes."""
    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        yield open_connection
        open_connection.rollback()
    engine.dispose()


# --- Settings ---

def test_url_is_read_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("OTHER=1\nDATABASE_URL=postgresql+psycopg://a:b@host/name\n", encoding="utf-8")
    assert db.read_database_url(env_file) == "postgresql+psycopg://a:b@host/name"


def test_environment_variable_wins_over_env_file(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "from-environment")
    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=from-file\n", encoding="utf-8")
    assert db.read_database_url(env_file) == "from-environment"


def test_missing_url_stops_with_clear_error(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(db.DatabaseSettingsError, match="DATABASE_URL not found"):
        db.read_database_url(tmp_path / "no_such_file")


def test_tests_never_use_the_real_database(test_url):
    assert test_url.database == config.TEST_DATABASE_NAME
    assert test_url.database != make_url(db.read_database_url()).database


# --- What was stored ---

def test_row_counts(summary):
    assert summary["districts"] == 35
    assert summary["groundwater_rows"] == EXPECTED_ROWS
    assert summary["rainfall_rows"] == EXPECTED_ROWS
    assert summary["demand_rows"] == 35


def test_district_ids_are_alphabetical(connection):
    stored = db.read_districts(connection)
    assert stored["district_id"].tolist() == list(range(1, 36))
    assert stored["name"].tolist() == sorted(config.DISTRICT_NAMES)


def test_gaul_codes_are_filled_from_v3_files_and_empty_with_v2_files(summary):
    using_v2 = config.SATELLITE_DIR == config.RAW_DIR
    assert summary["gaul_codes"] == (0 if using_v2 else len(config.DISTRICT_NAMES))


@pytest.mark.parametrize("table, value_column, flag_column, raw_column", [
    (db.groundwater_monthly, "gws_mm", "gws_flag", "gws_mm"),
    (db.rainfall_monthly, "rain_mm", "rain_flag", "rain_mm"),
])
def test_stored_values_exactly_match_the_csv_text(connection, table, value_column, flag_column, raw_column):
    """Python's csv reader is used on purpose: it shares no code with the path that loaded the data."""
    with open(config.COMBINED_CSV, encoding="utf-8", newline="") as csv_file:
        expected = [(int(row["district_id"]), row["month"], float(row[raw_column]), row[flag_column])
                    for row in csv.DictReader(csv_file)]
    stored = db.read_monthly(connection, table)
    found = [(row.district_id, row.month.strftime("%Y-%m"), getattr(row, value_column), row.quality_flag)
             for row in stored.itertuples()]
    assert found == expected


def test_months_are_stored_as_first_day_of_month(connection):
    stored = db.read_monthly(connection, db.rainfall_monthly)
    assert stored["month"].iloc[0] == datetime.date(2003, 2, 1)
    assert stored["month"].iloc[-1] == datetime.date.fromisoformat(config.LAST_MONTH + "-01")
    assert {month.day for month in stored["month"]} == {1}


def test_grace_gap_rows(summary):
    assert summary["grace_gap_rows"] == GRACE_GAP_ROWS


# --- Demand ---

def test_stored_demand_exactly_matches_the_csv_text(connection):
    """Python's csv reader is used on purpose: it shares no code with the path that loaded the data."""
    ids = clean.district_ids()
    with open(config.DEMAND_CSV, encoding="utf-8", newline="") as csv_file:
        expected = sorted(
            (ids[row["district"]], int(row["population_2023"]), int(float(row["tubewells_total"])),
             float(row["pop_density_per_km2"]), float(row["tubewells_per_100_km2"]), int(row["tubewells_estimated"]),
             row["shares_pbs_figures_with"] or None,
             float(row["pct_individually_owned"]) if row["pct_individually_owned"] else None)
            for row in csv.DictReader(csv_file))
    stored = db.read_demand(connection).astype(object)
    assert list(stored.where(stored.notna(), None).itertuples(index=False, name=None)) == expected


def test_sohbatpur_is_flagged_and_its_ownership_is_null_not_zero(connection, summary):
    assert summary["districts_with_estimated_tubewells"] == 1
    assert summary["districts_with_ownership"] == 34
    stored = db.read_demand(connection).set_index("district_id")
    sohbatpur = stored.loc[config.DISTRICT_NAMES.index("Sohbatpur") + 1]
    assert sohbatpur["tubewells_estimated"] == 1
    assert pd.isna(sohbatpur["pct_individually_owned"])


def test_either_area_measure_gives_the_same_district_ranking(connection):
    """The per-km2 figures use the demand script's area; this proves PostGIS's area would rank districts the same."""
    stored = db.read_demand(connection).merge(db.read_districts(connection), on="district_id")
    in_sibi_block = stored["shares_pbs_figures_with"].notna()
    block_area = stored["area_km2"].where(~in_sibi_block, stored.loc[in_sibi_block, "area_km2"].sum())
    postgis_density = stored["population_2023"] / block_area
    postgis_tubewells = stored["tubewells_total"] / block_area * 100
    assert postgis_density.rank().equals(stored["pop_density_per_km2"].rank())
    assert postgis_tubewells.rank().equals(stored["tubewells_per_100_km2"].rank())


def test_database_rejects_demand_for_a_district_that_does_not_exist(connection):
    row = clean.build_demand_rows().iloc[[0]].assign(district_id=99)
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.demand, row)


def test_database_rejects_a_second_demand_row_for_a_district(connection):
    row = clean.build_demand_rows().iloc[[0]]
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.demand, row)


def test_missing_demand_file_keeps_the_old_data(test_url, summary, tmp_path):
    with pytest.raises(clean.DataValidationError, match="prepare_demand_data"):
        db.load_database(test_url, demand_csv=tmp_path / "no_such_file.csv")

    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        assert db.database_summary(open_connection)["demand_rows"] == 35
    engine.dispose()


# --- Trends and evidence tests ---

def test_trend_and_evidence_row_counts(summary):
    assert summary["trend_rows"] == TREND_ROWS
    assert summary["evidence_test_rows"] == EVIDENCE_TEST_ROWS


def test_stored_trends_equal_a_fresh_calculation(connection):
    groundwater, rainfall = clean.split_combined()
    pd.testing.assert_frame_equal(db.read_trends(connection), analysis.build_trend_rows(groundwater, rainfall))


def test_stored_evidence_tests_equal_a_fresh_calculation(connection):
    groundwater, rainfall = clean.split_combined()
    trend_rows = analysis.build_trend_rows(groundwater, rainfall)
    latitudes = analysis.district_latitudes(clean.build_district_rows())
    expected = analysis.build_evidence_rows(trend_rows, clean.build_demand_rows(), latitudes)
    pd.testing.assert_frame_equal(db.read_evidence_tests(connection), expected)


def test_every_district_has_all_three_trend_measures(connection):
    stored = db.read_trends(connection)
    assert (stored.groupby("variable")["district_id"].nunique() == 35).all()
    assert set(stored["variable"]) == {config.VARIABLE_GROUNDWATER, config.VARIABLE_RAINFALL_ANNUAL,
                                       config.VARIABLE_RAINFALL_MONTHLY}


def test_database_rejects_a_second_trend_for_the_same_district_and_measure(connection):
    row = db.read_trends(connection).iloc[[0]]
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.trends, row)


def test_database_rejects_a_trend_for_a_district_that_does_not_exist(connection):
    row = db.read_trends(connection).iloc[[0]].assign(district_id=99)
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.trends, row)


def test_database_rejects_a_second_copy_of_an_evidence_test(connection):
    row = db.read_evidence_tests(connection).iloc[[0]]
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.evidence_tests, row)


def test_failed_load_keeps_the_old_trends_and_tests(test_url, summary, tmp_path):
    short_csv = tmp_path / "short.csv"
    # The oldest row is left out, so the load reaches the database and is refused there by the row count
    pd.read_csv(config.COMBINED_CSV).iloc[1:].to_csv(short_csv, index=False)
    with pytest.raises(clean.DataValidationError,
                       match=f"groundwater_rows: expected {EXPECTED_ROWS}, found {EXPECTED_ROWS - 1}"):
        db.load_database(test_url, combined_csv=short_csv)

    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        kept = db.database_summary(open_connection)
    engine.dispose()
    assert kept["trend_rows"] == TREND_ROWS
    assert kept["evidence_test_rows"] == EVIDENCE_TEST_ROWS


# --- Forecasts, backtest results and model accuracy ---

def csv_rows(path):
    """Read a CSV with Python's csv reader on purpose: it shares no code with the path that loaded the data."""
    with open(path, encoding="utf-8", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def number_or_none(value):
    """Take a CSV cell or a stored value; return a number, or None if it is empty."""
    if value == "" or value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    return float(value)


def test_forecast_result_row_counts(summary):
    assert summary["forecast_rows"] == FORECAST_ROWS
    assert summary["backtest_rows"] == BACKTEST_ROWS
    assert summary["accuracy_rows"] == ACCURACY_ROWS
    assert summary["backtest_rows_out_of_date"] == 0


def test_stored_forecasts_exactly_match_the_csv_text(connection):
    expected = [(int(row["district_id"]), row["model"], row["month"], int(row["horizon_month"]),
                 float(row["yhat_mm"]), number_or_none(row["lower_mm"]), number_or_none(row["upper_mm"]),
                 row["below_floor"] == "True", row["trained_until"]) for row in csv_rows(config.FORECAST_CSV)]
    found = [(row.district_id, row.model, f"{row.month:%Y-%m}", row.horizon_month, row.yhat_mm,
              number_or_none(row.lower_mm), number_or_none(row.upper_mm), bool(row.below_floor),
              f"{row.trained_until:%Y-%m}") for row in db.read_forecasts(connection).itertuples()]
    assert found == expected


def test_stored_backtest_results_exactly_match_the_csv_text(connection):
    expected = [(int(row["district_id"]), row["model"], row["origin"], row["month"], int(row["horizon_month"]),
                 float(row["predicted_mm"]), number_or_none(row["lower_mm"]), number_or_none(row["upper_mm"]),
                 float(row["actual_mm"])) for row in csv_rows(config.BACKTEST_CSV)]
    found = [(row.district_id, row.model, f"{row.origin:%Y-%m}", f"{row.month:%Y-%m}", row.horizon_month,
              row.predicted_mm, number_or_none(row.lower_mm), number_or_none(row.upper_mm), row.actual_mm)
             for row in db.read_backtest_results(connection).itertuples()]
    assert found == expected


def test_stored_model_accuracy_exactly_matches_the_csv_text(connection):
    expected = [(int(row["district_id"]), row["model"], int(row["horizon_year"]), float(row["rmse_mm"]),
                 float(row["mae_mm"]), number_or_none(row["coverage_pct"]), row["used_for_tuning"] == "True")
                for row in csv_rows(config.ACCURACY_CSV)]
    found = [(row.district_id, row.model, row.horizon_year, row.rmse_mm, row.mae_mm,
              number_or_none(row.coverage_pct), bool(row.used_for_tuning))
             for row in db.read_model_accuracy(connection).itertuples()]
    assert found == expected


def test_stored_run_time_is_the_one_in_the_run_record(connection):
    run_at = set(db.read_forecasts(connection)["run_at"])
    assert run_at == {pd.Timestamp(clean.read_forecast_run()["run_at"])}


def test_arima_and_prophet_have_a_band_and_a_coverage_figure_and_seasonal_naive_has_neither(connection):
    forecasts = db.read_forecasts(connection)
    accuracy = db.read_model_accuracy(connection)
    has_band = forecasts["model"].isin(config.MODELS_WITH_BAND)
    assert forecasts.loc[has_band, ["lower_mm", "upper_mm"]].notna().all(axis=None)
    assert forecasts.loc[~has_band, ["lower_mm", "upper_mm"]].isna().all(axis=None)
    assert accuracy["coverage_pct"].notna().equals(accuracy["model"].isin(config.MODELS_WITH_BAND))
    assert set(forecasts.loc[~has_band, "model"]) == {config.MODEL_SEASONAL_NAIVE}


def test_the_model_shown_is_stored_with_its_band_for_every_district_and_month(connection):
    forecasts = db.read_forecasts(connection)
    shown = forecasts[forecasts["model"] == config.MODEL_SHOWN]
    assert config.MODEL_SHOWN == config.MODEL_ARIMA
    assert len(shown) == 35 * 60
    assert shown.groupby("district_id")["horizon_month"].apply(list).map(lambda m: m == list(range(1, 61))).all()
    assert (shown["lower_mm"] < shown["yhat_mm"]).all() and (shown["yhat_mm"] < shown["upper_mm"]).all()
    # The comparison models are still stored beside it, labelled by model
    assert set(forecasts["model"]) == set(config.FORECAST_MODELS)


def test_below_floor_flags_agree_with_the_stored_groundwater(connection, summary):
    """The flag is worked out again here from the stored tables, for every forecast row of every model."""
    lowest = db.read_monthly(connection, db.groundwater_monthly).groupby("district_id")["gws_mm"].min()
    forecasts = db.read_forecasts(connection)
    expected = forecasts["yhat_mm"] < forecasts["district_id"].map(lowest)
    assert forecasts["below_floor"].astype(bool).equals(expected)
    assert summary["forecast_flags_out_of_date"] == 0
    shown_flagged = forecasts[forecasts["below_floor"] & (forecasts["model"] == config.MODEL_SHOWN)]
    assert summary["shown_forecasts_below_floor"] == len(shown_flagged)
    assert len(shown_flagged) > 0  # They are stored as the model gave them: flagged, never capped at the floor


def test_accuracy_from_tuning_cutoffs_is_stored_apart_from_the_reported_accuracy(connection):
    accuracy = db.read_model_accuracy(connection)
    kinds = accuracy.groupby(["district_id", "model", "horizon_year"])["used_for_tuning"].apply(sorted)
    assert len(kinds) == 35 * 4 * 5
    assert kinds.map(lambda values: values == [False, True]).all()


def test_forecast_keys_start_with_district_and_month():
    """Section 7b asks for an index on (district_id, month); the primary key provides it."""
    assert list(db.forecasts.primary_key.columns.keys())[:2] == ["district_id", "month"]
    assert list(db.backtest_results.primary_key.columns.keys())[:2] == ["district_id", "month"]


def test_database_rejects_a_second_forecast_for_the_same_district_month_and_model(connection):
    row = db.read_forecasts(connection).iloc[[0]]
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.forecasts, row)


def test_database_rejects_a_forecast_for_a_district_that_does_not_exist(connection):
    row = db.read_forecasts(connection).iloc[[0]].assign(district_id=99)
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.forecasts, row)


def test_database_rejects_a_second_accuracy_row_for_the_same_key(connection):
    row = db.read_model_accuracy(connection).iloc[[0]]
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.model_accuracy, row)


def assert_forecast_results_were_kept(test_url):
    """Check that the test database still holds the forecast results it held before a refused load."""
    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        kept = db.database_summary(open_connection)
    engine.dispose()
    assert (kept["forecast_rows"], kept["backtest_rows"], kept["accuracy_rows"]) == (
        FORECAST_ROWS, BACKTEST_ROWS, ACCURACY_ROWS)


def test_missing_forecast_file_names_the_command_and_keeps_the_old_data(test_url, summary, tmp_path):
    with pytest.raises(clean.DataValidationError, match="python -m core.evaluate"):
        db.load_database(test_url, forecast_csv=tmp_path / "no_such_file.csv")
    assert_forecast_results_were_kept(test_url)


def test_forecasts_trained_on_older_data_are_refused(test_url, summary, tmp_path):
    older = tmp_path / "forecasts.csv"
    pd.read_csv(config.FORECAST_CSV).assign(trained_until="2026-04").to_csv(older, index=False)
    with pytest.raises(clean.DataValidationError, match="forecasts were trained to .*run python -m core.evaluate"):
        db.load_database(test_url, forecast_csv=older)
    assert_forecast_results_were_kept(test_url)


def test_a_below_floor_flag_that_disagrees_with_the_data_is_refused(test_url, summary, tmp_path):
    wrong = tmp_path / "forecasts.csv"
    forecasts = pd.read_csv(config.FORECAST_CSV)
    forecasts.loc[0, "below_floor"] = not forecasts.loc[0, "below_floor"]
    forecasts.to_csv(wrong, index=False)
    with pytest.raises(clean.DataValidationError, match="1 below_floor flags disagree with the stored"):
        db.load_database(test_url, forecast_csv=wrong)
    assert_forecast_results_were_kept(test_url)


def test_backtest_results_scored_against_other_values_are_refused(test_url, summary, tmp_path):
    other = tmp_path / "backtest.csv"
    backtest = pd.read_csv(config.BACKTEST_CSV)
    backtest.loc[0, "actual_mm"] += 1.0
    backtest.to_csv(other, index=False)
    with pytest.raises(clean.DataValidationError, match="1 backtest rows were scored against other"):
        db.load_database(test_url, backtest_csv=other)
    assert_forecast_results_were_kept(test_url)


# --- Stress levels and the risk index ---

def test_stress_and_risk_row_counts(summary):
    assert summary["stress_rows"] == STRESS_ROWS
    assert summary["stress_forecast_rows"] == STRESS_FORECAST_ROWS
    assert summary["risk_rows"] == RISK_ROWS


def test_stored_stress_levels_equal_a_fresh_calculation(connection):
    groundwater, _ = clean.split_combined()
    expected = stress.build_stress_rows(groundwater, clean.build_forecast_rows())
    pd.testing.assert_frame_equal(db.read_stress_monthly(connection), expected)


def test_stored_risk_index_equals_a_fresh_calculation(connection):
    groundwater, rainfall = clean.split_combined()
    expected = risk_index.build_risk_rows(analysis.build_trend_rows(groundwater, rainfall),
                                          analysis.rainfall_deficit_rows(rainfall), clean.build_demand_rows(),
                                          groundwater["month"].max())
    pd.testing.assert_frame_equal(db.read_risk_index(connection), expected)


def test_stress_rows_hold_the_stored_values_and_the_stored_forecast_of_the_model_shown(connection):
    stored = db.read_stress_monthly(connection)
    forecasts = db.read_forecasts(connection)
    shown = forecasts[forecasts["model"] == config.MODEL_SHOWN]
    rated = stored[stored["is_forecast"]].merge(shown, on=["district_id", "month"])
    assert len(rated) == STRESS_FORECAST_ROWS
    assert (rated["value_mm"] == rated["yhat_mm"]).all()
    real = stored[~stored["is_forecast"]].merge(db.read_monthly(connection, db.groundwater_monthly),
                                                on=["district_id", "month"])
    assert len(real) == EXPECTED_ROWS
    assert (real["value_mm"] == real["gws_mm"]).all()


def test_database_rejects_a_second_stress_row_for_the_same_district_and_month(connection):
    row = db.read_stress_monthly(connection).iloc[[0]]
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.stress_monthly, row)


def test_database_rejects_a_second_risk_row_for_the_same_district_and_month(connection):
    row = db.read_risk_index(connection).iloc[[0]]
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.risk_index, row)


def test_database_rejects_a_risk_row_for_a_district_that_does_not_exist(connection):
    row = db.read_risk_index(connection).iloc[[0]].assign(district_id=99)
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.risk_index, row)


def test_a_refused_load_keeps_the_old_stress_levels_and_risk_index(test_url, summary, tmp_path):
    changed = tmp_path / "forecasts.csv"
    forecasts = pd.read_csv(config.FORECAST_CSV)
    forecasts.assign(yhat_mm=forecasts["yhat_mm"] + 100, trained_until="2026-04").to_csv(changed, index=False)
    with pytest.raises(clean.DataValidationError):
        db.load_database(test_url, forecast_csv=changed)

    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        kept_stress = db.read_stress_monthly(open_connection)
        kept_risk_rows = len(db.read_risk_index(open_connection))
    engine.dispose()
    groundwater, _ = clean.split_combined()
    pd.testing.assert_frame_equal(kept_stress, stress.build_stress_rows(groundwater, clean.build_forecast_rows()))
    assert kept_risk_rows == RISK_ROWS


# --- Map shapes ---

def test_all_shapes_are_valid_multipolygons_in_longitude_latitude(summary):
    assert summary["valid_shapes"] == 35
    assert summary["valid_simplified_shapes"] == 35
    assert summary["multipolygons"] == 35
    assert summary["correct_srid"] == 35


def test_total_area_agrees_with_the_verified_figure(summary):
    assert summary["total_area_km2"] == pytest.approx(
        config.MAP_TOTAL_AREA_KM2, rel=config.MAP_AREA_TOLERANCE_PERCENT / 100)


def test_simplified_boundaries_are_small_and_lighter_than_full_detail(summary):
    assert summary["simplified_boundaries_kb"] < config.MAX_BOUNDARIES_KB
    assert summary["simplified_boundaries_kb"] < summary["full_boundaries_kb"]


def test_simplifying_barely_changes_any_district_area(summary):
    assert summary["largest_area_change_percent"] < config.MAX_SIMPLIFIED_AREA_CHANGE_PERCENT


def test_required_indexes_exist(summary):
    assert "idx_districts_geom" in summary["indexes"]
    assert "groundwater_monthly_pkey" in summary["indexes"]
    assert "rainfall_monthly_pkey" in summary["indexes"]
    assert "demand_pkey" in summary["indexes"]
    assert "trends_pkey" in summary["indexes"]
    assert "evidence_tests_pkey" in summary["indexes"]
    assert "forecasts_pkey" in summary["indexes"]
    assert "backtest_results_pkey" in summary["indexes"]
    assert "model_accuracy_pkey" in summary["indexes"]
    assert "stress_monthly_pkey" in summary["indexes"]
    assert "risk_index_pkey" in summary["indexes"]


# --- Protection ---

def test_database_rejects_a_district_that_does_not_exist(connection):
    row = pd.DataFrame([{"district_id": 99, "month": datetime.date(2003, 2, 1), "rain_mm": 1.0,
                         "quality_flag": "ok"}])
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.rainfall_monthly, row)


def test_database_rejects_a_duplicate_district_month(connection):
    row = pd.DataFrame([{"district_id": 1, "month": datetime.date(2003, 2, 1), "rain_mm": 1.0,
                         "quality_flag": "ok"}])
    with pytest.raises(IntegrityError):
        db.insert_rows(connection, db.rainfall_monthly, row)


def test_empty_value_is_stored_as_null_and_stays_flagged(connection):
    row = pd.DataFrame([{"district_id": 1, "month": datetime.date(1999, 1, 1), "rain_mm": float("nan"),
                         "quality_flag": config.FLAG_MISSING}])
    db.insert_rows(connection, db.rainfall_monthly, row)
    stored = db.read_monthly(connection, db.rainfall_monthly).iloc[0]
    assert stored["month"] == datetime.date(1999, 1, 1)
    assert pd.isna(stored["rain_mm"])
    assert stored["quality_flag"] == config.FLAG_MISSING


def test_failed_load_keeps_the_old_data(test_url, summary, tmp_path):
    short_csv = tmp_path / "short.csv"
    # The oldest row is left out: without the newest one, the rainfall deficit would stop the run before the check
    pd.read_csv(config.COMBINED_CSV).iloc[1:].to_csv(short_csv, index=False)
    with pytest.raises(clean.DataValidationError,
                       match=f"rainfall_rows: expected {EXPECTED_ROWS}, found {EXPECTED_ROWS - 1}"):
        db.load_database(test_url, combined_csv=short_csv)

    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        assert db.database_summary(open_connection)["rainfall_rows"] == EXPECTED_ROWS
    engine.dispose()


def test_loading_twice_gives_the_same_result(test_url, summary):
    assert db.load_database(test_url) == summary


# --- Run log (Part 7) ---

def read_runs(test_url):
    """Return every run recorded in the test database's run log."""
    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        runs = db.read_pipeline_runs(open_connection)
    engine.dispose()
    return runs


def test_run_log_survives_a_rebuild(test_url, summary):
    now = datetime.datetime.now(datetime.timezone.utc)
    db.record_run({"started_at": now, "finished_at": now, "data_last_month": None, "status": config.RUN_FAILED,
                   "notes": "test: a step failed"}, test_url)
    started = datetime.datetime.now(datetime.timezone.utc)
    db.load_database(test_url, run={"started_at": started, "notes": "test: rebuild"})

    failed, success = read_runs(test_url).iloc[-2:].to_dict("records")
    assert (failed["status"], failed["notes"], failed["data_last_month"]) == (config.RUN_FAILED, "test: a step failed",
                                                                              None)
    assert (success["status"], success["notes"]) == (config.RUN_SUCCESS, "test: rebuild")
    assert success["data_last_month"] == datetime.date.fromisoformat(config.LAST_MONTH + "-01")
    assert success["started_at"] == started
    assert success["finished_at"] > success["started_at"]
    assert success["run_id"] > failed["run_id"]


def test_failed_load_records_no_run(test_url, summary, tmp_path):
    before = len(read_runs(test_url))
    with pytest.raises(clean.DataValidationError, match="prepare_demand_data"):
        db.load_database(test_url, demand_csv=tmp_path / "no_such_file.csv",
                         run={"started_at": datetime.datetime.now(datetime.timezone.utc), "notes": "test"})
    assert len(read_runs(test_url)) == before


def test_reachable_database_passes_the_connection_check(test_url):
    db.check_connection(test_url)


def test_unreachable_database_is_reported_with_what_to_do():
    with pytest.raises(db.DatabaseUnavailableError, match="docker compose up -d --wait"):
        db.check_connection("postgresql+psycopg://nobody:nothing@127.0.0.1:1/nothing")

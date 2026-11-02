"""Tests for core/db.py. They use a separate test database, so the real data is never touched.

The database must be running: if these fail to connect, open Docker Desktop and run docker compose up -d.
"""

import csv
import datetime

import pandas as pd
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from core import analysis, clean, config, db

EXPECTED_ROWS = 9_800
GRACE_GAP_ROWS = 385
TREND_ROWS = 105  # 35 districts x 3 measures
EVIDENCE_TEST_ROWS = 8  # 4 tests + test 1 again without 8 districts + 3 for the geography check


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


def test_gaul_codes_stay_empty_with_v2_files(summary):
    assert summary["gaul_codes"] == 0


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
    assert stored["month"].iloc[-1] == datetime.date(2026, 5, 1)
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
    pd.read_csv(config.COMBINED_CSV).iloc[:-1].to_csv(short_csv, index=False)
    with pytest.raises(clean.DataValidationError):
        db.load_database(test_url, combined_csv=short_csv)

    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        kept = db.database_summary(open_connection)
    engine.dispose()
    assert kept["trend_rows"] == TREND_ROWS
    assert kept["evidence_test_rows"] == EVIDENCE_TEST_ROWS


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
    pd.read_csv(config.COMBINED_CSV).iloc[:-1].to_csv(short_csv, index=False)
    with pytest.raises(clean.DataValidationError, match="rainfall_rows: expected 9800, found 9799"):
        db.load_database(test_url, combined_csv=short_csv)

    engine = db.get_engine(test_url)
    with engine.connect() as open_connection:
        assert db.database_summary(open_connection)["rainfall_rows"] == EXPECTED_ROWS
    engine.dispose()


def test_loading_twice_gives_the_same_result(test_url, summary):
    assert db.load_database(test_url) == summary

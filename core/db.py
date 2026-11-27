"""The only database code in the project: table definitions, loading, checks and reads.

Run from the project root: python -m core.db
"""

import logging
import time
from datetime import datetime, timezone

import pandas as pd
from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from sqlalchemy import (Boolean, Column, Date, DateTime, Double, ForeignKey, Integer, MetaData, PrimaryKeyConstraint,
                        SmallInteger, Table, Text, create_engine, inspect, select, text)
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from core import analysis, clean, config, stress
from core import risk_index as risk  # A short name, because risk_index is also the name of a table below

logger = logging.getLogger(__name__)

metadata = MetaData()

districts = Table(
    "districts", metadata,
    Column("district_id", SmallInteger, primary_key=True, autoincrement=False),
    Column("name", Text, nullable=False, unique=True),
    Column("gaul_code", Text),  # Empty with v2 files, which contain no codes
    Column("area_km2", Double),
    # GeoAlchemy2 adds the GIST index (a map-shape index) to geom automatically
    Column("geom", Geometry("MULTIPOLYGON", srid=config.MAP_SRID), nullable=False),
    # The lighter copy for the website; geom stays at full detail for area calculations
    Column("geom_simplified", Geometry("MULTIPOLYGON", srid=config.MAP_SRID, spatial_index=False)),
)

# The primary key (district_id, month) is also the index that section 7b asks for.
groundwater_monthly = Table(
    "groundwater_monthly", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), primary_key=True),
    Column("month", Date, primary_key=True),
    Column("gws_mm", Double),  # May be empty: cleaning keeps such rows and flags them "missing"
    Column("grace_gap", SmallInteger, nullable=False),
    Column("quality_flag", Text, nullable=False),
)

rainfall_monthly = Table(
    "rainfall_monthly", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), primary_key=True),
    Column("month", Date, primary_key=True),
    Column("rain_mm", Double),
    Column("quality_flag", Text, nullable=False),
)

# Fixed snapshots (population 2023, tubewells 2024), not a time series, so one row per district.
demand = Table(
    "demand", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), primary_key=True, autoincrement=False),
    Column("population_2023", Integer, nullable=False),
    Column("tubewells_total", Integer, nullable=False),
    Column("pop_density_per_km2", Double, nullable=False),
    Column("tubewells_per_100_km2", Double, nullable=False),
    Column("tubewells_estimated", SmallInteger, nullable=False),
    Column("shares_pbs_figures_with", Text),  # Empty unless PBS counts this district inside another
    Column("pct_individually_owned", Double),  # Empty where PBS has no figure (Sohbatpur); never zero
)

# variable names the measure: config.VARIABLE_GROUNDWATER, _RAINFALL_ANNUAL or _RAINFALL_MONTHLY
trends = Table(
    "trends", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), primary_key=True, autoincrement=False),
    Column("variable", Text, primary_key=True),
    Column("sen_slope_mm_per_year", Double, nullable=False),
    Column("mk_p_value", Double, nullable=False),
    Column("trend", Text, nullable=False),
)

# One test can appear twice: on all districts, and again without the boundary-mismatch ones
evidence_tests = Table(
    "evidence_tests", metadata,
    Column("test_name", Text, primary_key=True),
    Column("n_districts", SmallInteger, nullable=False),
    Column("spearman_rho", Double, nullable=False),
    Column("p_value", Double, nullable=False),
    Column("excludes_boundary_mismatch", Boolean, primary_key=True),
)

# One row per future month for each model. The forecast shown is the one whose model is config.MODEL_SHOWN; the
# other two are kept so the comparison can be checked. The key starts with (district_id, month), so it is also
# the index section 7b asks for.
forecasts = Table(
    "forecasts", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), nullable=False),
    Column("model", Text, nullable=False),
    Column("month", Date, nullable=False),
    Column("horizon_month", SmallInteger, nullable=False),  # 1 to 60: months after trained_until
    Column("yhat_mm", Double, nullable=False),
    Column("lower_mm", Double),  # The 80% band; empty for seasonal-naive, which has none
    Column("upper_mm", Double),
    # True when the forecast is under the district's lowest real value. The forecast itself is never changed.
    Column("below_floor", Boolean, nullable=False),
    Column("trained_until", Date, nullable=False),
    Column("run_at", DateTime(timezone=True), nullable=False),
    PrimaryKeyConstraint("district_id", "month", "model"),
)

# Every forecast the backtest made, beside what really happened. origin is the cut-off: the last month the model
# was allowed to see. The band is kept so the coverage in model_accuracy can be checked from these rows.
backtest_results = Table(
    "backtest_results", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), nullable=False),
    Column("model", Text, nullable=False),
    Column("origin", Date, nullable=False),
    Column("month", Date, nullable=False),
    Column("horizon_month", SmallInteger, nullable=False),
    Column("predicted_mm", Double, nullable=False),
    Column("lower_mm", Double),
    Column("upper_mm", Double),
    Column("actual_mm", Double, nullable=False),
    PrimaryKeyConstraint("district_id", "month", "model", "origin"),
)

# used_for_tuning is part of the key: accuracy on the cut-offs that chose the settings is stored apart from the
# accuracy that is reported, and must never be shown as if it were a fair measure.
model_accuracy = Table(
    "model_accuracy", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), nullable=False),
    Column("model", Text, nullable=False),
    Column("horizon_year", SmallInteger, nullable=False),  # 1 to 5
    Column("rmse_mm", Double, nullable=False),
    Column("mae_mm", Double, nullable=False),
    Column("coverage_pct", Double),  # Empty for seasonal-naive, which has no band
    Column("used_for_tuning", Boolean, nullable=False),
    PrimaryKeyConstraint("district_id", "model", "horizon_year", "used_for_tuning"),
)

# Every real month and every future month of the model shown (config.MODEL_SHOWN). The primary key
# (district_id, month) is also the index section 7b asks for.
stress_monthly = Table(
    "stress_monthly", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), primary_key=True),
    Column("month", Date, primary_key=True),
    Column("value_mm", Double, nullable=False),
    Column("percentile", Double, nullable=False),  # Among the district's real values for the same calendar month
    Column("stress_level", Text, nullable=False),
    Column("is_forecast", Boolean, nullable=False),
    # True within FLOOR_MARGIN_MM of the district's lowest real value, or under it; the level is never changed
    Column("on_floor", Boolean, nullable=False),
)

# One row per district for each newest data month (as_of_month). A rebuild stores the current one only.
risk_index = Table(
    "risk_index", metadata,
    Column("district_id", SmallInteger, ForeignKey("districts.district_id"), primary_key=True, autoincrement=False),
    Column("as_of_month", Date, primary_key=True),
    Column("depletion_score", Double, nullable=False),
    Column("rainfall_deficit_score", Double, nullable=False),
    Column("extraction_score", Double, nullable=False),
    Column("composite_score", Double, nullable=False),
    Column("rank", SmallInteger, nullable=False),  # 1 = most urgent; tied districts share the better rank
)

# The run log has its own MetaData, so a rebuild (which drops and recreates every table above) keeps it: it records
# when the pipeline ran and how it ended, which cannot be worked out again from the raw files.
run_log = MetaData()

pipeline_runs = Table(
    "pipeline_runs", run_log,
    Column("run_id", Integer, primary_key=True, autoincrement=True),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True), nullable=False),
    Column("data_last_month", Date),  # Empty if the run failed before the data was loaded
    Column("status", Text, nullable=False),  # config.RUN_SUCCESS or config.RUN_FAILED
    Column("notes", Text),  # Step times, or the error that stopped the run
)


class DatabaseSettingsError(Exception):
    """DATABASE_URL could not be found, so the program cannot connect."""


class DatabaseUnavailableError(Exception):
    """The database server cannot be reached, so the pipeline stops before doing any work."""


# --- Connecting ---

def read_database_url(env_file=config.ENV_FILE):
    """Take the .env path; return DATABASE_URL. A real environment variable wins over the file."""
    database_url = config.env_setting("DATABASE_URL", env_file)
    if not database_url:
        raise DatabaseSettingsError(f"DATABASE_URL not found. Create {env_file} from .env.example.")
    return database_url


def new_engine(database_url, **options):
    """Take a database address; return an engine whose connection attempts give up after the configured time limit."""
    return create_engine(database_url, connect_args={"connect_timeout": config.DATABASE_CONNECT_TIMEOUT_SECONDS},
                         **options)


def get_engine(database_url=None):
    """Take a database address (default: DATABASE_URL); return an engine, which holds a pool of connections."""
    return new_engine(database_url or read_database_url(), pool_pre_ping=True)


def check_connection(database_url=None):
    """Take a database address (default: DATABASE_URL); stop with what to do if its server cannot be reached.

    It connects to PostgreSQL's built-in database, because the project's own may not have been created yet.
    """
    url = make_url(database_url or read_database_url())
    engine = new_engine(url.set(database=config.MAINTENANCE_DATABASE))
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as error:
        raise DatabaseUnavailableError(
            f"The database at {url.host}:{url.port} cannot be reached. {config.DATABASE_HELP}") from error
    finally:
        engine.dispose()


def create_database_if_missing(database_url):
    """Take a database address; create that database and switch on PostGIS if they are not there yet."""
    url = make_url(database_url)
    # CREATE DATABASE cannot run inside a transaction, hence AUTOCOMMIT
    admin = new_engine(url.set(database=config.MAINTENANCE_DATABASE), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.execute(text("SELECT 1 FROM pg_database WHERE datname = :name"),
                                    {"name": url.database}).scalar()
        if not exists:
            quoted_name = admin.dialect.identifier_preparer.quote(url.database)
            connection.execute(text(f"CREATE DATABASE {quoted_name}"))
    admin.dispose()

    engine = new_engine(url)
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    engine.dispose()


# --- Writing ---

def insert_rows(connection, table, frame):
    """Take a table and a pandas table of its rows; insert them. Empty values become database NULLs."""
    rows = frame.astype(object).where(frame.notna(), None).to_dict("records")
    connection.execute(table.insert(), rows)


def insert_districts(connection, district_rows):
    """Take the rows from clean.build_district_rows; insert them with their full-detail shapes."""
    connection.execute(districts.insert(), [
        {"district_id": row["district_id"], "name": row["name"], "gaul_code": row["gaul_code"],
         "geom": WKTElement(row["geometry_wkt"], srid=config.MAP_SRID)}
        for row in district_rows])


def insert_run(connection, run):
    """Take a run record (the columns of pipeline_runs except run_id); add it to the run log, creating the log if
    this database has none yet."""
    run_log.create_all(connection)
    connection.execute(pipeline_runs.insert(), [run])


def record_run(run, database_url=None):
    """Take a run record; add it to the run log in its own transaction. Used for runs that failed before the load."""
    database_url = database_url or read_database_url()
    create_database_if_missing(database_url)
    engine = get_engine(database_url)
    try:
        with engine.begin() as connection:
            insert_run(connection, run)
    finally:
        engine.dispose()


def compute_area_and_simplified_shapes(connection):
    """Fill area_km2 from the full shapes (measured on the curved Earth) and store the simplified shapes once."""
    connection.execute(text("""
        UPDATE districts
        SET area_km2 = ST_Area(geom::geography) / :square_metres,
            geom_simplified = ST_Multi(ST_SimplifyPreserveTopology(geom, :tolerance))
    """), {"square_metres": config.SQUARE_METRES_PER_KM2, "tolerance": config.SIMPLIFY_TOLERANCE_DEGREES})


# --- Reading ---

def read_districts(connection):
    """Return one row per district: id, name, GAUL code and area, in district_id order. No shapes."""
    rows = connection.execute(select(districts.c.district_id, districts.c.name, districts.c.gaul_code,
                                     districts.c.area_km2).order_by(districts.c.district_id)).mappings().all()
    return pd.DataFrame(rows)


def read_monthly(connection, table):
    """Take groundwater_monthly or rainfall_monthly; return all its rows, sorted by district and month."""
    rows = connection.execute(select(table).order_by(table.c.district_id, table.c.month)).mappings().all()
    return pd.DataFrame(rows)


def read_demand(connection):
    """Return one row of demand figures per district, in district_id order."""
    rows = connection.execute(select(demand).order_by(demand.c.district_id)).mappings().all()
    return pd.DataFrame(rows)


def read_trends(connection):
    """Return one row per district per measure, sorted by district and measure."""
    rows = connection.execute(select(trends).order_by(trends.c.district_id, trends.c.variable)).mappings().all()
    return pd.DataFrame(rows)


def read_evidence_tests(connection):
    """Return one row per evidence test, sorted by test name, with the all-districts version first."""
    rows = connection.execute(select(evidence_tests).order_by(
        evidence_tests.c.test_name, evidence_tests.c.excludes_boundary_mismatch)).mappings().all()
    return pd.DataFrame(rows)


def read_forecasts(connection):
    """Return every forecast row, sorted by district, model and month."""
    rows = connection.execute(select(forecasts).order_by(
        forecasts.c.district_id, forecasts.c.model, forecasts.c.month)).mappings().all()
    stored = pd.DataFrame(rows)
    # The database gives a time back in its own time-zone setting; UTC is the same on every computer
    stored["run_at"] = stored["run_at"].dt.tz_convert("UTC")
    return stored


def read_backtest_results(connection):
    """Return every backtest row, sorted by district, model, cut-off and month."""
    rows = connection.execute(select(backtest_results).order_by(
        backtest_results.c.district_id, backtest_results.c.model, backtest_results.c.origin,
        backtest_results.c.month)).mappings().all()
    return pd.DataFrame(rows)


def read_model_accuracy(connection):
    """Return every accuracy row, sorted by district, model and horizon year, with the reported cut-offs first."""
    rows = connection.execute(select(model_accuracy).order_by(
        model_accuracy.c.district_id, model_accuracy.c.model, model_accuracy.c.horizon_year,
        model_accuracy.c.used_for_tuning)).mappings().all()
    return pd.DataFrame(rows)


def read_stress_monthly(connection):
    """Return every stress row, sorted by district and month."""
    rows = connection.execute(select(stress_monthly).order_by(
        stress_monthly.c.district_id, stress_monthly.c.month)).mappings().all()
    return pd.DataFrame(rows)


def read_risk_index(connection):
    """Return every risk-index row, sorted by district and newest data month."""
    rows = connection.execute(select(risk_index).order_by(
        risk_index.c.district_id, risk_index.c.as_of_month)).mappings().all()
    return pd.DataFrame(rows)


def read_pipeline_runs(connection):
    """Return every recorded run of the pipeline, oldest first."""
    rows = connection.execute(select(pipeline_runs).order_by(pipeline_runs.c.run_id)).mappings().all()
    return pd.DataFrame(rows, columns=list(pipeline_runs.c.keys()))


# --- Reading for the web API (step A1): only the rows and columns each answer needs ---
# Months leave the database as 'YYYY-MM' text, and one district's months as lists in month order, so the API only
# passes the answers on.

def read_latest_run(connection):
    """Return the newest successful pipeline run as a dict (run_id, finished_at, data_last_month as 'YYYY-MM'),
    or None if there is none, or if this database has no run log (one built by python -m core.db alone)."""
    if not inspect(connection).has_table(pipeline_runs.name):
        return None
    row = connection.execute(text("""
        SELECT run_id, finished_at, to_char(data_last_month, 'YYYY-MM') AS data_last_month
        FROM pipeline_runs WHERE status = :success ORDER BY run_id DESC LIMIT 1
    """), {"success": config.RUN_SUCCESS}).mappings().first()
    return dict(row) if row else None


def read_coverage(connection):
    """Return the first and last real month and the first and last forecast month stored, as 'YYYY-MM'."""
    return dict(connection.execute(text("""
        SELECT to_char(MIN(month) FILTER (WHERE NOT is_forecast), 'YYYY-MM') AS first_month,
               to_char(MAX(month) FILTER (WHERE NOT is_forecast), 'YYYY-MM') AS last_month,
               to_char(MIN(month) FILTER (WHERE is_forecast), 'YYYY-MM') AS first_forecast_month,
               to_char(MAX(month) FILTER (WHERE is_forecast), 'YYYY-MM') AS last_forecast_month
        FROM stress_monthly
    """)).mappings().one())


def read_district_list(connection):
    """Return one dict per district in district_id order: id, name, GAUL code, area, and boundary_mismatch, which
    is True where the map and PBS areas differ by more than 20% (config.BOUNDARY_MISMATCH_DISTRICTS)."""
    rows = connection.execute(select(
        districts.c.district_id, districts.c.name, districts.c.gaul_code, districts.c.area_km2,
        districts.c.name.in_(config.BOUNDARY_MISMATCH_DISTRICTS).label("boundary_mismatch"),
    ).order_by(districts.c.district_id)).mappings().all()
    return [dict(row) for row in rows]


def read_boundaries_geojson(connection):
    """Return the simplified district shapes as one GeoJSON FeatureCollection (text), built inside the database.

    Each feature carries district_id and name. Coordinates have config.GEOJSON_DECIMALS decimal places.
    """
    return connection.execute(text("""
        SELECT json_build_object(
                   'type', 'FeatureCollection',
                   'features', json_agg(json_build_object(
                       'type', 'Feature',
                       'id', district_id,
                       'properties', json_build_object('district_id', district_id, 'name', name),
                       'geometry', ST_AsGeoJSON(geom_simplified, :decimals)::json) ORDER BY district_id))::text
        FROM districts
    """), {"decimals": config.GEOJSON_DECIMALS}).scalar_one()


def read_district_monthly(connection, district_id):
    """Take a district_id; return its real months as one dict of lists, oldest first, or None if there is no such
    district. Lists: months, gws_mm, rain_mm, grace_gap, gws_flag, rain_flag, and on_floor (within the floor margin
    of the district's lowest real value, or under it)."""
    row = connection.execute(text("""
        SELECT array_agg(to_char(g.month, 'YYYY-MM') ORDER BY g.month) AS months,
               array_agg(g.gws_mm ORDER BY g.month) AS gws_mm,
               array_agg(r.rain_mm ORDER BY g.month) AS rain_mm,
               array_agg(g.grace_gap = 1 ORDER BY g.month) AS grace_gap,
               array_agg(g.quality_flag ORDER BY g.month) AS gws_flag,
               array_agg(r.quality_flag ORDER BY g.month) AS rain_flag,
               array_agg(s.on_floor ORDER BY g.month) AS on_floor
        FROM groundwater_monthly AS g
        LEFT JOIN rainfall_monthly AS r ON r.district_id = g.district_id AND r.month = g.month
        LEFT JOIN stress_monthly AS s ON s.district_id = g.district_id AND s.month = g.month AND NOT s.is_forecast
        WHERE g.district_id = :district_id
    """), {"district_id": district_id}).mappings().one()
    return dict(row) if row["months"] else None


def read_district_forecast(connection, district_id, model):
    """Take a district_id and a model; return its future months as one dict of lists, or None if there are none.

    Lists: months, horizon_month, yhat_mm, lower_mm, upper_mm, below_floor, and on_floor, which is filled for the
    model shown (config.MODEL_SHOWN) only. Also trained_until ('YYYY-MM') and run_at.
    """
    row = connection.execute(text("""
        SELECT array_agg(to_char(f.month, 'YYYY-MM') ORDER BY f.month) AS months,
               array_agg(f.horizon_month ORDER BY f.month) AS horizon_month,
               array_agg(f.yhat_mm ORDER BY f.month) AS yhat_mm,
               array_agg(f.lower_mm ORDER BY f.month) AS lower_mm,
               array_agg(f.upper_mm ORDER BY f.month) AS upper_mm,
               array_agg(f.below_floor ORDER BY f.month) AS below_floor,
               array_agg(s.on_floor ORDER BY f.month) AS on_floor,
               to_char(MIN(f.trained_until), 'YYYY-MM') AS trained_until,
               MIN(f.run_at) AS run_at
        FROM forecasts AS f
        LEFT JOIN stress_monthly AS s
               ON s.district_id = f.district_id AND s.month = f.month AND s.is_forecast AND f.model = :shown
        WHERE f.district_id = :district_id AND f.model = :model
    """), {"district_id": district_id, "model": model, "shown": config.MODEL_SHOWN}).mappings().one()
    return dict(row) if row["months"] else None


def read_district_backtest(connection, district_id, model, origins):
    """Take a district_id, a model and cut-offs ('YYYY-MM'); return the backtest rows from those cut-offs.

    One row per cut-off and forecast month, oldest first: origin and month ('YYYY-MM'), horizon_month,
    predicted_mm, lower_mm, upper_mm and actual_mm. Empty if there are none.
    """
    return pd.read_sql(text("""
        SELECT to_char(origin, 'YYYY-MM') AS origin, to_char(month, 'YYYY-MM') AS month, horizon_month,
               predicted_mm, lower_mm, upper_mm, actual_mm
        FROM backtest_results
        WHERE district_id = :district_id AND model = :model AND to_char(origin, 'YYYY-MM') = ANY(:origins)
        ORDER BY origin, month
    """), connection, params={"district_id": district_id, "model": model, "origins": list(origins)},
        # A model without a band has only empty band values: they must still read as empty numbers
        dtype={"lower_mm": "float64", "upper_mm": "float64"})


def stored_rows(connection):
    """Return {table name: every row now stored}, for the tables a load fills from pandas tables."""
    return {
        "groundwater_monthly": read_monthly(connection, groundwater_monthly),
        "rainfall_monthly": read_monthly(connection, rainfall_monthly),
        "demand": read_demand(connection),
        "trends": read_trends(connection),
        "evidence_tests": read_evidence_tests(connection),
        "forecasts": read_forecasts(connection),
        "backtest_results": read_backtest_results(connection),
        "model_accuracy": read_model_accuracy(connection),
        "stress_monthly": read_stress_monthly(connection),
        "risk_index": read_risk_index(connection),
    }


def database_summary(connection):
    """Return the key facts about what is stored, as a dict, for the load check, tests and the run log."""
    shapes = connection.execute(text("""
        SELECT COUNT(*) AS districts,
               COUNT(*) FILTER (WHERE ST_IsValid(geom)) AS valid_shapes,
               COUNT(*) FILTER (WHERE ST_IsValid(geom_simplified)) AS valid_simplified_shapes,
               COUNT(*) FILTER (WHERE GeometryType(geom) = 'MULTIPOLYGON'
                                  AND GeometryType(geom_simplified) = 'MULTIPOLYGON') AS multipolygons,
               COUNT(*) FILTER (WHERE ST_SRID(geom) = :srid AND ST_SRID(geom_simplified) = :srid) AS correct_srid,
               COUNT(gaul_code) AS gaul_codes,
               SUM(area_km2) AS total_area_km2,
               MAX(ABS(ST_Area(geom_simplified::geography) / :square_metres - area_km2) / area_km2 * 100)
                   AS largest_area_change_percent,
               SUM(OCTET_LENGTH(ST_AsGeoJSON(geom, :decimals)))::float8 / 1024 AS full_boundaries_kb,
               SUM(OCTET_LENGTH(ST_AsGeoJSON(geom_simplified, :decimals)))::float8 / 1024 AS simplified_boundaries_kb
        FROM districts
    """), {"srid": config.MAP_SRID, "square_metres": config.SQUARE_METRES_PER_KM2,
           "decimals": config.GEOJSON_DECIMALS}).mappings().one()
    groundwater = connection.execute(text("""
        SELECT COUNT(*) AS groundwater_rows, SUM(grace_gap) AS grace_gap_rows FROM groundwater_monthly
    """)).mappings().one()
    rainfall_rows = connection.execute(text("SELECT COUNT(*) FROM rainfall_monthly")).scalar()
    demand_counts = connection.execute(text("""
        SELECT COUNT(*) AS demand_rows,
               SUM(tubewells_estimated) AS districts_with_estimated_tubewells,
               COUNT(pct_individually_owned) AS districts_with_ownership
        FROM demand
    """)).mappings().one()
    trend_rows = connection.execute(text("SELECT COUNT(*) FROM trends")).scalar()
    evidence_test_rows = connection.execute(text("SELECT COUNT(*) FROM evidence_tests")).scalar()
    # A backtest row is out of date if the real value it was scored against is no longer the stored one
    forecasting = connection.execute(text("""
        SELECT (SELECT COUNT(*) FROM forecasts) AS forecast_rows,
               (SELECT COUNT(*) FROM forecasts WHERE below_floor AND model = :shown) AS shown_forecasts_below_floor,
               (SELECT COUNT(*) FROM forecasts
                JOIN (SELECT district_id, MIN(gws_mm) AS lowest FROM groundwater_monthly GROUP BY district_id)
                     AS lowest_values USING (district_id)
                WHERE below_floor IS DISTINCT FROM (yhat_mm < lowest)) AS forecast_flags_out_of_date,
               (SELECT COUNT(*) FROM model_accuracy) AS accuracy_rows,
               COUNT(*) AS backtest_rows,
               COUNT(*) FILTER (WHERE backtest.actual_mm IS DISTINCT FROM groundwater.gws_mm)
                   AS backtest_rows_out_of_date
        FROM backtest_results AS backtest
        LEFT JOIN groundwater_monthly AS groundwater USING (district_id, month)
    """), {"shown": config.MODEL_SHOWN}).mappings().one()
    stress_counts = connection.execute(text("""
        SELECT COUNT(*) AS stress_rows,
               COUNT(*) FILTER (WHERE is_forecast) AS stress_forecast_rows,
               COUNT(*) FILTER (WHERE on_floor) AS stress_on_floor_rows,
               (SELECT COUNT(*) FROM risk_index) AS risk_rows
        FROM stress_monthly
    """)).mappings().one()
    indexes = connection.execute(text("""
        SELECT indexname FROM pg_indexes WHERE tablename = ANY(:tables) ORDER BY indexname
    """), {"tables": list(metadata.tables)}).scalars().all()
    return {**shapes, **groundwater, "rainfall_rows": rainfall_rows, **demand_counts, "trend_rows": trend_rows,
            "evidence_test_rows": evidence_test_rows, **forecasting, **stress_counts, "indexes": list(indexes)}


# --- Checking a load before it is kept ---

def load_problems(connection, loaded):
    """Take {table name: the rows that were loaded}; return a list of what is wrong with the result (empty = good)."""
    summary = database_summary(connection)
    district_count = len(config.DISTRICT_NAMES)
    expected_rows = district_count * len(clean.expected_months())
    expected_counts = {
        "districts": district_count, "valid_shapes": district_count, "valid_simplified_shapes": district_count,
        "multipolygons": district_count, "correct_srid": district_count,
        "groundwater_rows": expected_rows, "rainfall_rows": expected_rows, "demand_rows": district_count,
        "stress_rows": expected_rows + district_count * config.FORECAST_HORIZON_MONTHS,
        "stress_forecast_rows": district_count * config.FORECAST_HORIZON_MONTHS, "risk_rows": district_count,
    }
    problems = [f"{name}: expected {expected}, found {summary[name]}"
                for name, expected in expected_counts.items() if summary[name] != expected]
    if read_districts(connection)["name"].tolist() != list(config.DISTRICT_NAMES):
        problems.append("district names or ids differ from core/config.py")
    if abs(summary["total_area_km2"] / config.MAP_TOTAL_AREA_KM2 - 1) * 100 > config.MAP_AREA_TOLERANCE_PERCENT:
        problems.append(f"total area {summary['total_area_km2']:.0f} km2 is far from {config.MAP_TOTAL_AREA_KM2}")
    if summary["simplified_boundaries_kb"] > config.MAX_BOUNDARIES_KB:
        problems.append(f"simplified boundaries are {summary['simplified_boundaries_kb']:.0f} KB")
    if summary["largest_area_change_percent"] > config.MAX_SIMPLIFIED_AREA_CHANGE_PERCENT:
        problems.append(f"simplifying changed a district's area by {summary['largest_area_change_percent']:.2f}%")
    stored = stored_rows(connection)
    problems += [f"stored {name} rows differ from the rows that were loaded"
                 for name, rows in loaded.items() if not stored[name].equals(rows)]

    # Forecast results are made by a separate, slow step, so they could belong to older data than the rest
    newest_month = loaded["groundwater_monthly"]["month"].max()
    trained_until = set(loaded["forecasts"]["trained_until"])
    if trained_until != {newest_month}:
        problems.append(f"forecasts were trained to {sorted(map(str, trained_until))} but the data ends on "
                        f"{newest_month}: run python -m core.evaluate")
    if summary["forecast_flags_out_of_date"]:
        problems.append(f"{summary['forecast_flags_out_of_date']} below_floor flags disagree with the stored "
                        "groundwater values: run python -m core.evaluate")
    if summary["backtest_rows_out_of_date"]:
        problems.append(f"{summary['backtest_rows_out_of_date']} backtest rows were scored against other "
                        "groundwater values than the stored ones: run python -m core.evaluate")
    return problems


# --- Run everything ---

def load_database(database_url=None, districts_geojson=config.DISTRICTS_GEOJSON, combined_csv=config.COMBINED_CSV,
                  demand_csv=config.DEMAND_CSV, forecast_csv=config.FORECAST_CSV, backtest_csv=config.BACKTEST_CSV,
                  accuracy_csv=config.ACCURACY_CSV, forecast_run_file=config.FORECAST_RUN_FILE, run=None):
    """Rebuild the tables from the project's files; return database_summary, or stop and keep the old data.

    Everything happens in one transaction (an all-or-nothing unit of work). If any step or check fails,
    the database returns to exactly how it was before. If run is given ({"started_at", "notes"}), a successful
    load is recorded in the run log in the same transaction, so the log never claims data the tables do not hold.
    """
    database_url = database_url or read_database_url()
    clean.validate_boundaries(districts_geojson)
    district_rows = clean.build_district_rows(districts_geojson)
    groundwater, rainfall = clean.split_combined(combined_csv)
    demand_rows = clean.build_demand_rows(demand_csv)
    # A rebuild drops every table, so the results worked out from these rows are stored again with them
    trend_rows = analysis.build_trend_rows(groundwater, rainfall)
    evidence_rows = analysis.build_evidence_rows(trend_rows, demand_rows, analysis.district_latitudes(district_rows))
    # The forecast results take minutes to make, so they are read from the files python -m core.evaluate wrote
    # instead of being worked out again here. Stress levels and the risk index take a second, so they are.
    forecast_rows = clean.build_forecast_rows(forecast_csv, forecast_run_file)
    risk_rows = risk.build_risk_rows(trend_rows, analysis.rainfall_deficit_rows(rainfall), demand_rows,
                                     groundwater["month"].max())
    # Table name -> its rows, in the order they are inserted
    loaded = {
        "groundwater_monthly": groundwater,
        "rainfall_monthly": rainfall,
        "demand": demand_rows,
        "trends": trend_rows,
        "evidence_tests": evidence_rows,
        "forecasts": forecast_rows,
        "backtest_results": clean.build_backtest_rows(backtest_csv),
        "model_accuracy": clean.build_accuracy_rows(accuracy_csv),
        "stress_monthly": stress.build_stress_rows(groundwater, forecast_rows),
        "risk_index": risk_rows,
    }

    create_database_if_missing(database_url)
    engine = get_engine(database_url)
    try:
        with engine.begin() as connection:
            metadata.drop_all(connection)
            metadata.create_all(connection)
            insert_districts(connection, district_rows)
            compute_area_and_simplified_shapes(connection)
            for name, rows in loaded.items():
                insert_rows(connection, metadata.tables[name], rows)
            problems = load_problems(connection, loaded)
            if problems:
                raise clean.DataValidationError("Database load: " + "; ".join(problems))
            if run is not None:
                insert_run(connection, {"started_at": run["started_at"], "finished_at": datetime.now(timezone.utc),
                                        "data_last_month": groundwater["month"].max(),
                                        "status": config.RUN_SUCCESS, "notes": run["notes"]})
            return database_summary(connection)
    finally:
        engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    summary = load_database()
    for name, value in summary.items():
        logger.info("%s: %s", name, f"{value:,.2f}" if isinstance(value, float) else value)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

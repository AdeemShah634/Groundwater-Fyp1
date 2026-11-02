"""The only database code in the project: table definitions, loading, checks and reads.

Run from the project root: python -m core.db
"""

import logging
import os
import time
from pathlib import Path

import pandas as pd
from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from sqlalchemy import (Boolean, Column, Date, Double, ForeignKey, Integer, MetaData, SmallInteger, Table, Text,
                        create_engine, select, text)
from sqlalchemy.engine import make_url

from core import analysis, clean, config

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


class DatabaseSettingsError(Exception):
    """DATABASE_URL could not be found, so the program cannot connect."""


# --- Connecting ---

def read_database_url(env_file=config.ENV_FILE):
    """Take the .env path; return DATABASE_URL. A real environment variable wins over the file."""
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    if Path(env_file).exists():
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "DATABASE_URL":
                return value.strip()
    raise DatabaseSettingsError(f"DATABASE_URL not found. Create {env_file} from .env.example.")


def get_engine(database_url=None):
    """Take a database address (default: DATABASE_URL); return an engine, which holds a pool of connections."""
    return create_engine(database_url or read_database_url(), pool_pre_ping=True)


def create_database_if_missing(database_url):
    """Take a database address; create that database and switch on PostGIS if they are not there yet."""
    url = make_url(database_url)
    # CREATE DATABASE cannot run inside a transaction, hence AUTOCOMMIT
    admin = create_engine(url.set(database=config.MAINTENANCE_DATABASE), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.execute(text("SELECT 1 FROM pg_database WHERE datname = :name"),
                                    {"name": url.database}).scalar()
        if not exists:
            quoted_name = admin.dialect.identifier_preparer.quote(url.database)
            connection.execute(text(f"CREATE DATABASE {quoted_name}"))
    admin.dispose()

    engine = create_engine(url)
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
    indexes = connection.execute(text("""
        SELECT indexname FROM pg_indexes
        WHERE tablename IN ('districts', 'groundwater_monthly', 'rainfall_monthly', 'demand', 'trends',
                            'evidence_tests')
        ORDER BY indexname
    """)).scalars().all()
    return {**shapes, **groundwater, "rainfall_rows": rainfall_rows, **demand_counts, "trend_rows": trend_rows,
            "evidence_test_rows": evidence_test_rows, "indexes": list(indexes)}


# --- Checking a load before it is kept ---

def load_problems(connection, groundwater, rainfall, demand_rows, trend_rows, evidence_rows):
    """Take what should have been stored; return a list of differences from what really was (empty = good)."""
    summary = database_summary(connection)
    district_count = len(config.DISTRICT_NAMES)
    expected_rows = district_count * len(clean.expected_months())
    expected_counts = {
        "districts": district_count, "valid_shapes": district_count, "valid_simplified_shapes": district_count,
        "multipolygons": district_count, "correct_srid": district_count,
        "groundwater_rows": expected_rows, "rainfall_rows": expected_rows, "demand_rows": district_count,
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
    if not read_monthly(connection, groundwater_monthly).equals(groundwater):
        problems.append("stored groundwater rows differ from the combined table")
    if not read_monthly(connection, rainfall_monthly).equals(rainfall):
        problems.append("stored rainfall rows differ from the combined table")
    if not read_demand(connection).equals(demand_rows):
        problems.append("stored demand rows differ from the demand file")
    if not read_trends(connection).equals(trend_rows):
        problems.append("stored trends differ from the calculated ones")
    if not read_evidence_tests(connection).equals(evidence_rows):
        problems.append("stored evidence tests differ from the calculated ones")
    return problems


# --- Run everything ---

def load_database(database_url=None, districts_geojson=config.DISTRICTS_GEOJSON, combined_csv=config.COMBINED_CSV,
                  demand_csv=config.DEMAND_CSV):
    """Rebuild the tables from the project's files; return database_summary, or stop and keep the old data.

    Everything happens in one transaction (an all-or-nothing unit of work). If any step or check fails,
    the database returns to exactly how it was before.
    """
    database_url = database_url or read_database_url()
    clean.validate_boundaries(districts_geojson)
    district_rows = clean.build_district_rows(districts_geojson)
    groundwater, rainfall = clean.split_combined(combined_csv)
    demand_rows = clean.build_demand_rows(demand_csv)
    # A rebuild drops every table, so the results worked out from these rows are stored again with them
    trend_rows = analysis.build_trend_rows(groundwater, rainfall)
    evidence_rows = analysis.build_evidence_rows(trend_rows, demand_rows, analysis.district_latitudes(district_rows))

    create_database_if_missing(database_url)
    engine = get_engine(database_url)
    try:
        with engine.begin() as connection:
            metadata.drop_all(connection)
            metadata.create_all(connection)
            insert_districts(connection, district_rows)
            compute_area_and_simplified_shapes(connection)
            insert_rows(connection, groundwater_monthly, groundwater)
            insert_rows(connection, rainfall_monthly, rainfall)
            insert_rows(connection, demand, demand_rows)
            insert_rows(connection, trends, trend_rows)
            insert_rows(connection, evidence_tests, evidence_rows)
            problems = load_problems(connection, groundwater, rainfall, demand_rows, trend_rows, evidence_rows)
            if problems:
                raise clean.DataValidationError("Database load: " + "; ".join(problems))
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

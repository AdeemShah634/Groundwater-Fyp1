"""Load, validate and clean the raw data, then write combined_monthly.csv and the data quality report.

Run from the project root: python -m core.clean
"""

import hashlib
import json
import logging
import time
from pathlib import Path

import pandas as pd
from shapely.geometry import MultiPolygon, Polygon, shape

from core import config

logger = logging.getLogger(__name__)

COMBINED_COLUMNS = ["district_id", "district", "month", "gws_mm", "rain_mm", "grace_gap", "gws_flag", "rain_flag"]
DEMAND_COLUMNS = ["district_id", "population_2023", "tubewells_total", "pop_density_per_km2", "tubewells_per_100_km2",
                  "tubewells_estimated", "shares_pbs_figures_with", "pct_individually_owned"]
FORECAST_FILE_COLUMNS = ["district_id", "model", "month", "horizon_month", "yhat_mm", "lower_mm", "upper_mm",
                         "below_floor", "trained_until"]
FORECAST_COLUMNS = FORECAST_FILE_COLUMNS + ["run_at"]  # The time of the run is kept in the run record
BACKTEST_COLUMNS = ["district_id", "model", "origin", "month", "horizon_month", "predicted_mm", "lower_mm",
                    "upper_mm", "actual_mm"]
ACCURACY_COLUMNS = ["district_id", "model", "horizon_year", "rmse_mm", "mae_mm", "coverage_pct", "used_for_tuning"]


class DataValidationError(Exception):
    """A raw file differs from what CLAUDE.md expects, so the run must stop rather than guess."""


# --- Fingerprints ---

def sha256_of_file(path):
    """Take a file path; return its SHA-256 fingerprint as text."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def raw_data_files(raw_dir, checksums_file):
    """Take a raw folder; return every data file in it, sorted, leaving out the checksums file itself.

    Saved satellite updates are left out too: each has its own checksums file, written when it was saved.
    """
    updates = Path(raw_dir) / config.SATELLITE_UPDATES_DIR.name
    return sorted(path for path in Path(raw_dir).rglob("*")
                  if path.is_file() and path != Path(checksums_file) and updates not in path.parents)


def compute_checksums(raw_dir, checksums_file):
    """Take the raw folder; return {relative path: fingerprint} for every data file."""
    return {path.relative_to(raw_dir).as_posix(): sha256_of_file(path)
            for path in raw_data_files(raw_dir, checksums_file)}


def ensure_checksums(raw_dir=config.RAW_DIR, checksums_file=config.CHECKSUMS_FILE, create_if_missing=True):
    """Create the checksums file on the first run, or compare against it later.

    It is never rewritten once it exists, so a changed raw file stops the run instead of being
    quietly accepted as the new normal. With create_if_missing=False a missing checksums file stops
    the run too. Returns the number of files covered.
    """
    current = compute_checksums(raw_dir, checksums_file)
    if not Path(checksums_file).exists():
        if not create_if_missing:
            raise DataValidationError(f"{checksums_file} is missing, so the files cannot be proven unchanged")
        lines = [f"{fingerprint}  {name}" for name, fingerprint in current.items()]
        Path(checksums_file).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        return len(current)

    recorded = dict(reversed(line.split("  ", 1)) for line in
                    Path(checksums_file).read_text(encoding="utf-8").splitlines())
    problems = [f"changed: {name}" for name in current.keys() & recorded.keys() if current[name] != recorded[name]]
    problems += [f"missing: {name}" for name in recorded.keys() - current.keys()]
    problems += [f"not recorded: {name}" for name in current.keys() - recorded.keys()]
    if problems:
        raise DataValidationError("Raw files differ from CHECKSUMS.txt: " + "; ".join(sorted(problems)))
    return len(current)


# --- Monthly satellite files ---

def load_monthly(path):
    """Take a CSV path; return its rows."""
    return pd.read_csv(path, dtype={"district": str, "month": str})


def expected_months(last_month=None):
    """Take the newest month (default: that of the satellite files in use); return every month from FIRST_MONTH to
    it as 'YYYY-MM' text."""
    return pd.period_range(config.FIRST_MONTH, last_month or config.LAST_MONTH, freq="M").astype(str)


def validate_monthly(monthly, value_column, completeness_column, last_month=None):
    """Take one monthly table and its expected newest month (default: that of the satellite files in use); return
    its extraction version ('v2' or 'v3'), or stop listing every problem."""
    columns = set(monthly.columns)
    version_columns = {
        "v2": {"district", "month", value_column},
        "v3": {"district", "gaul2_code", "month", value_column, completeness_column},
    }
    version = next((name for name, expected in version_columns.items() if columns == expected), None)
    if version is None:
        raise DataValidationError(f"Unexpected columns for {value_column}: {sorted(columns)}")

    problems = []
    names = set(monthly["district"])
    if names != set(config.DISTRICT_NAMES):
        wrong = names.symmetric_difference(config.DISTRICT_NAMES)
        problems.append(f"district names differ from the 35 map names: {sorted(map(str, wrong))}")
    if monthly.duplicated(["district", "month"]).any():
        problems.append(f"{int(monthly.duplicated(['district', 'month']).sum())} duplicate district-month rows")

    expected_rows = pd.MultiIndex.from_product([sorted(config.DISTRICT_NAMES), expected_months(last_month)])
    found_rows = pd.MultiIndex.from_frame(monthly[["district", "month"]])
    if expected_rows.difference(found_rows).size or found_rows.difference(expected_rows).size:
        problems.append(f"{expected_rows.difference(found_rows).size} expected rows absent, "
                        f"{found_rows.difference(expected_rows).size} rows outside the expected months")
    if problems:
        raise DataValidationError(f"{value_column}: " + "; ".join(problems))
    return version


def check_same_version(versions):
    """Take the version of each satellite file; return the shared version, or stop if they are mixed."""
    if len(set(versions)) != 1:
        raise DataValidationError("v2 and v3 files must not be mixed: use all three from the same extraction")
    return versions[0]


def build_flags(monthly, value_column, completeness_column, minimum_complete):
    """Take one monthly table; return one quality flag per row. Values themselves are never changed.

    Later rules overwrite earlier ones, so a row shows its most serious problem. v2 files have no
    completeness column, so the newest month (the one at risk of being partial) cannot be proven complete.
    """
    flags = pd.Series(config.FLAG_OK, index=monthly.index, dtype=object)
    if completeness_column in monthly.columns:
        flags = flags.mask(~(monthly[completeness_column] >= minimum_complete), config.FLAG_INCOMPLETE)
    else:
        flags = flags.mask(monthly["month"] == monthly["month"].max(), config.FLAG_UNVERIFIED)
    flags = flags.mask(monthly[value_column] < 0, config.FLAG_INVALID)
    return flags.mask(monthly[value_column].isna(), config.FLAG_MISSING)


def district_ids():
    """Return {district name: district_id}, numbered alphabetically from 1."""
    return {name: position for position, name in enumerate(config.DISTRICT_NAMES, start=1)}


def build_combined(groundwater, rainfall):
    """Take validated groundwater and rainfall tables; return the 8-column combined table, sorted."""
    groundwater = groundwater.assign(gws_flag=build_flags(
        groundwater, "gws_mm", "days_in_data", config.MIN_DAILY_IMAGES_PER_MONTH))
    rainfall = rainfall.assign(rain_flag=build_flags(
        rainfall, "rain_mm", "pentads_in_data", config.PENTADS_PER_MONTH))

    combined = groundwater[["district", "month", "gws_mm", "gws_flag"]].merge(
        rainfall[["district", "month", "rain_mm", "rain_flag"]], on=["district", "month"], validate="one_to_one")
    combined["district_id"] = combined["district"].map(district_ids())
    combined["grace_gap"] = combined["month"].between(
        config.GRACE_GAP_FIRST_MONTH, config.GRACE_GAP_LAST_MONTH).astype(int)
    return combined.sort_values(["district_id", "month"], ignore_index=True)[COMBINED_COLUMNS]


def check_usable(combined):
    """Take the combined table; stop, naming the months, if any value is empty, negative or from an incomplete month.

    Cleaning only flags such rows. The later steps need whole months (Part 7 decision): a part-month of rain would
    look like a drought, so the pipeline stops instead of using or dropping them.
    """
    flags = combined[["gws_flag", "rain_flag"]]
    unusable = combined[flags.isin(config.UNUSABLE_FLAGS).any(axis=1)]
    if len(unusable):
        found = sorted(set(flags.stack()) & set(config.UNUSABLE_FLAGS))
        raise DataValidationError(
            f"{len(unusable)} rows in {', '.join(sorted(unusable['month'].unique()))} are flagged {', '.join(found)}. "
            "The later steps need whole months; the data quality report lists the flags. Wait until the month is "
            "complete in Earth Engine, then download again.")


# --- District boundaries ---

def validate_boundaries(path=config.DISTRICTS_GEOJSON):
    """Take the GeoJSON path; return {version, features, geometry_types}, or stop listing every problem."""
    geojson = json.loads(Path(path).read_text(encoding="utf-8"))
    features = geojson["features"]
    problems = []

    # A GeoJSON file with no "crs" entry is longitude/latitude by the format's own standard.
    stated_crs = json.dumps(geojson.get("crs", "CRS84"))
    if "CRS84" not in stated_crs and "4326" not in stated_crs:
        problems.append(f"unexpected coordinate system: {stated_crs}")

    names = [feature["properties"].get("district") for feature in features]
    if sorted(map(str, names)) != sorted(config.DISTRICT_NAMES):
        problems.append(f"district names differ: {sorted(set(map(str, names)) ^ set(config.DISTRICT_NAMES))}")

    for name, feature in zip(names, features):
        geometry = shape(feature["geometry"])
        if not geometry.is_valid or geometry.is_empty:
            problems.append(f"invalid shape: {name}")
        elif not (config.MIN_LONGITUDE <= geometry.bounds[0] and geometry.bounds[2] <= config.MAX_LONGITUDE
                  and config.MIN_LATITUDE <= geometry.bounds[1] and geometry.bounds[3] <= config.MAX_LATITUDE):
            problems.append(f"coordinates outside Balochistan: {name}")
    if problems:
        raise DataValidationError("Boundaries: " + "; ".join(problems))

    types = pd.Series([feature["geometry"]["type"] for feature in features]).value_counts().to_dict()
    version = "v3" if "gaul2_code" in features[0]["properties"] else "v2"
    return {"version": version, "features": len(features), "geometry_types": types}


def to_multipolygon(geometry):
    """Take a Polygon or MultiPolygon; return a MultiPolygon, so every district has the same shape type."""
    return MultiPolygon([geometry]) if isinstance(geometry, Polygon) else geometry


def build_district_rows(path=config.DISTRICTS_GEOJSON):
    """Take the GeoJSON path; return one dict per district, in district_id order, ready for the database.

    The geometry is returned as WKT, a text form of a shape. v2 files have no GAUL codes, so gaul_code
    stays None rather than being filled from another source.
    """
    features = json.loads(Path(path).read_text(encoding="utf-8"))["features"]
    ids = district_ids()
    rows = []
    for feature in features:
        properties = feature["properties"]
        code = properties.get("gaul2_code")
        rows.append({
            "district_id": ids[properties["district"]],
            "name": properties["district"],
            "gaul_code": None if code is None else str(code),
            "geometry_wkt": to_multipolygon(shape(feature["geometry"])).wkt,
        })
    return sorted(rows, key=lambda row: row["district_id"])


def first_day_of_month(months):
    """Take a column of 'YYYY-MM' text; return dates. The database stores each month as its first day."""
    return pd.to_datetime(months + "-01").dt.date


def split_combined(path=config.COMBINED_CSV):
    """Take the combined CSV path; return (groundwater, rainfall) tables shaped for the database."""
    combined = pd.read_csv(path)
    combined["month"] = first_day_of_month(combined["month"])
    groundwater = combined[["district_id", "month", "gws_mm", "grace_gap", "gws_flag"]].rename(
        columns={"gws_flag": "quality_flag"})
    rainfall = combined[["district_id", "month", "rain_mm", "rain_flag"]].rename(
        columns={"rain_flag": "quality_flag"})
    return groundwater, rainfall


# --- PBS demand files (checked here, prepared in Part 3) ---

def check_demand_files(population_csv=config.POPULATION_CSV, tubewells_csv=config.TUBEWELLS_CSV,
                       ownership_csv=config.OWNERSHIP_CSV):
    """Take the three PBS CSV paths; return their key totals, or stop listing every difference."""
    population = pd.read_csv(population_csv)
    tubewells = pd.read_csv(tubewells_csv)
    ownership = pd.read_csv(ownership_csv)
    population_total = int(population["population_2023"].sum())
    tubewells_total = int(tubewells["tubewells_total"].sum())
    empty_tubewells = tubewells.loc[tubewells["tubewells_total"].isna(), "district"].tolist()
    totals_match = tubewells.set_index("district")["tubewells_total"].equals(
        ownership.set_index("district")["private_tubewells_total"])

    problems = []
    if not len(population) == len(tubewells) == len(ownership) == config.PBS_DISTRICT_COUNT:
        problems.append(f"row counts {len(population)}, {len(tubewells)}, {len(ownership)}")
    if population_total != config.PBS_POPULATION_TOTAL:
        problems.append(f"population total {population_total}")
    if abs(tubewells_total - config.PBS_TUBEWELLS_TOTAL_ABOUT) > config.PBS_TUBEWELLS_TOLERANCE:
        problems.append(f"tubewell total {tubewells_total}")
    if empty_tubewells != [config.PBS_DISTRICT_WITHOUT_TUBEWELLS]:
        problems.append(f"districts with no tubewell figure: {empty_tubewells}")
    if not totals_match:
        problems.append("Table 8.12 totals differ from Table 8.11")
    if problems:
        raise DataValidationError("PBS files: " + "; ".join(problems))
    return {"districts": len(population), "population_total": population_total, "tubewells_total": tubewells_total}


def build_demand_rows(path=config.DEMAND_CSV):
    """Take the demand CSV path; return one row per district, in district_id order, ready for the database.

    Stops listing every difference instead of storing a wrong figure. Districts that share a PBS block
    repeat its figures, so totals count each PBS district once.
    """
    if not Path(path).exists():
        raise DataValidationError(f"{path} not found. Create it with: python -m scripts.prepare_demand_data")
    demand = pd.read_csv(path)
    one_per_pbs_district = demand.drop_duplicates("pbs_district")
    reported_tubewells = one_per_pbs_district.loc[one_per_pbs_district["tubewells_estimated"] == 0, "tubewells_total"]
    must_be_filled = ["population_2023", "tubewells_total", "pop_density_per_km2", "tubewells_per_100_km2"]
    no_ownership = demand.loc[demand["pct_individually_owned"].isna(), "district"].tolist()
    estimated = demand.loc[demand["tubewells_estimated"] == 1, "district"].tolist()

    problems = []
    if sorted(demand["district"]) != list(config.DISTRICT_NAMES):
        problems.append("district names differ from core/config.py")
    if demand[must_be_filled].isna().any(axis=None):
        problems.append("empty population or tubewell figures")
    if one_per_pbs_district["population_2023"].sum() != config.PBS_POPULATION_TOTAL:
        problems.append(f"population total {one_per_pbs_district['population_2023'].sum()}")
    if abs(reported_tubewells.sum() - config.PBS_TUBEWELLS_TOTAL_ABOUT) > config.PBS_TUBEWELLS_TOLERANCE:
        problems.append(f"tubewell total {reported_tubewells.sum()}")
    if no_ownership != [config.PBS_DISTRICT_WITHOUT_TUBEWELLS]:
        problems.append(f"districts with no ownership figure: {no_ownership}")
    if estimated != [config.PBS_DISTRICT_WITHOUT_TUBEWELLS]:
        problems.append(f"districts with estimated tubewells: {estimated}")
    if problems:
        raise DataValidationError("Demand file: " + "; ".join(problems))

    demand["district_id"] = demand["district"].map(district_ids())
    demand["tubewells_total"] = demand["tubewells_total"].astype(int)
    return demand.sort_values("district_id")[DEMAND_COLUMNS].reset_index(drop=True)


# --- Forecast results (checked here, made in Part 5 by python -m core.evaluate) ---

def read_forecast_run(run_file=config.FORECAST_RUN_FILE):
    """Take the path of the run record; return it: when the forecasts were made and how the settings were chosen."""
    if not Path(run_file).exists():
        raise DataValidationError(f"{run_file} not found. Create it with: python -m core.evaluate")
    return json.loads(Path(run_file).read_text(encoding="utf-8"))


def read_result_file(path, name, must_be_filled, rows_per_district_and_model):
    """Take a result file and what it must hold; return its rows, or stop listing every difference."""
    if not Path(path).exists():
        raise DataValidationError(f"{path} not found. Create it with: python -m core.evaluate")
    rows = pd.read_csv(path)
    expected_rows = len(config.DISTRICT_NAMES) * len(config.FORECAST_MODELS) * rows_per_district_and_model
    problems = []
    if len(rows) != expected_rows:
        problems.append(f"{len(rows)} rows, expected {expected_rows}")
    if set(rows["model"]) != set(config.FORECAST_MODELS):
        problems.append(f"models {sorted(set(rows['model']))}")
    if rows[must_be_filled].isna().any(axis=None):
        problems.append("empty values")
    if rows.loc[rows["model"].isin(config.MODELS_WITH_BAND)].isna().any(axis=None):
        problems.append("a band or coverage figure is empty for a model that has a band")
    if problems:
        raise DataValidationError(f"{name}: " + "; ".join(problems))
    return rows


def build_forecast_rows(forecast_csv=config.FORECAST_CSV, run_file=config.FORECAST_RUN_FILE):
    """Take the forecast file and its run record; return one row per district, model and future month.

    The file holds only what the models produced, so it is the same on every rerun. The time of the run
    comes from the run record.
    """
    forecasts = read_result_file(forecast_csv, "Forecast file", ["yhat_mm", "below_floor", "trained_until"],
                                 config.FORECAST_HORIZON_MONTHS)
    forecasts["month"] = first_day_of_month(forecasts["month"])
    forecasts["trained_until"] = first_day_of_month(forecasts["trained_until"])
    # UTC and whole microseconds: exactly the form in which the database gives a time back
    forecasts["run_at"] = pd.Timestamp(read_forecast_run(run_file)["run_at"]).tz_convert("UTC").as_unit("us")
    return forecasts[FORECAST_COLUMNS]


def build_backtest_rows(backtest_csv=config.BACKTEST_CSV):
    """Take the backtest file; return one row per district, model, cut-off and forecast month."""
    origins = len(config.TUNING_ORIGINS) + len(config.REPORTING_ORIGINS)
    backtest = read_result_file(backtest_csv, "Backtest file", ["predicted_mm", "actual_mm"],
                                origins * config.FORECAST_HORIZON_MONTHS)
    backtest["month"] = first_day_of_month(backtest["month"])
    backtest["origin"] = first_day_of_month(backtest["origin"])
    return backtest[BACKTEST_COLUMNS]


def build_accuracy_rows(accuracy_csv=config.ACCURACY_CSV):
    """Take the accuracy file; return one row per district, model and horizon year, for each kind of cut-off."""
    horizon_years = config.FORECAST_HORIZON_MONTHS // config.MONTHS_PER_YEAR
    kinds_of_cutoff = 2  # Tuning cut-offs and reporting cut-offs are kept apart
    accuracy = read_result_file(accuracy_csv, "Accuracy file", ["rmse_mm", "mae_mm"], horizon_years * kinds_of_cutoff)
    return accuracy[ACCURACY_COLUMNS]


# --- Data quality report ---

def largest_groundwater_jumps(combined):
    """Take the combined table; return the largest month-to-month groundwater changes, for reporting only."""
    change = combined.groupby("district_id")["gws_mm"].diff()
    jumps = combined.assign(change_mm=change, size_mm=change.abs())
    return jumps.nlargest(config.LARGEST_JUMPS_TO_REPORT, "size_mm")[["district", "month", "gws_mm", "change_mm"]]


def flag_rows(combined):
    """Take the combined table; return report table rows counting each flag in each flag column."""
    rows = []
    for column in ("gws_flag", "rain_flag"):
        counts = combined[column].value_counts()
        rows += [f"| `{column}` | `{flag}` | {count:,} |" for flag, count in counts.items()]
    return rows


def completeness_lines(version):
    """Take the extraction version; return the report's explanation of how a month's completeness is known."""
    if version == "v3":
        return [f"The v3 files count what went into each month, so completeness is proven: a month with fewer than "
                f"{config.MIN_DAILY_IMAGES_PER_MONTH} daily groundwater images or {config.PENTADS_PER_MONTH} rainfall "
                f"pentads is flagged `{config.FLAG_INCOMPLETE}`, and the pipeline stops on it."]
    return [f"`{config.FLAG_UNVERIFIED}` means the row cannot be proven complete, not that it is wrong. The v2 files "
            f"have no `days_in_data` or `pentads_in_data` columns, so the newest month ({config.LAST_MONTH}) is "
            "marked. Older months have the same missing columns, but CLAUDE.md records incomplete months as usually "
            "only the newest one, so they are marked `ok`."]


def method_line(version):
    """Take the extraction version; return the report's limitation line on the script that made the satellite files."""
    if version == "v3":
        return ("- The v3 files were made by `scripts/update_satellite_data.py`, with the method of "
                "`earthengine/extract_balochistan_gee_v3_latest.js`.")
    return ("- `02_extract_earthengine_30plus.js`, the script that made the v2 files, is not in the project. Part 7 "
            "checked their method another way: Earth Engine averages at "
            f"{config.EE_GROUNDWATER_SCALE_M:,} m (groundwater) and {config.EE_RAINFALL_SCALE_M:,} m (rainfall) "
            "reproduce the v2 values exactly.")


def build_report(combined, version, file_count, boundaries, demand):
    """Take every check's results; return the data quality report as Markdown text."""
    jump_rows = [f"| {row.district} | {row.month} | {row.gws_mm:.1f} | {row.change_mm:+.1f} |"
                 for row in largest_groundwater_jumps(combined).itertuples()]
    gap_rows = int(combined["grace_gap"].sum())
    gap_months = gap_rows // combined["district_id"].nunique()
    geometry_text = ", ".join(f"{count} {name}" for name, count in boundaries["geometry_types"].items())
    district_count = len(config.DISTRICT_NAMES)
    month_count = len(expected_months())
    gws_low, gws_high = config.EXPECTED_GWS_RANGE_MM
    rain_low, rain_high = config.EXPECTED_RAIN_RANGE_MM
    return "\n".join([
        "# Part 01 — Data quality report",
        "",
        "Generated by `python -m core.clean`. Values were checked and flagged, never changed.",
        "",
        "## Checks",
        "",
        "| Check | Expected | Found |",
        "|---|---|---|",
        f"| Satellite files used | The newest saved copy | "
        f"`{config.SATELLITE_DIR.relative_to(config.PROJECT_ROOT).as_posix()}/` |",
        f"| Extraction version of all three satellite files | Same | {version} |",
        f"| Raw files matching `CHECKSUMS.txt` | All | {file_count} of {file_count} |",
        f"| Combined rows | {district_count * month_count:,} | {len(combined):,} |",
        f"| Districts | {district_count} | {combined['district'].nunique()} |",
        f"| Months | {month_count} ({config.FIRST_MONTH} to {config.LAST_MONTH}) | {combined['month'].nunique()} "
        f"({combined['month'].min()} to {combined['month'].max()}) |",
        f"| Empty groundwater values | 0 | {int(combined['gws_mm'].isna().sum())} |",
        f"| Empty rainfall values | 0 | {int(combined['rain_mm'].isna().sum())} |",
        f"| Groundwater range (mm of stored water) | {gws_low} to {gws_high} | {combined['gws_mm'].min():.1f} to "
        f"{combined['gws_mm'].max():.1f} |",
        f"| Rainfall range (mm per month) | {rain_low} to {rain_high} | {combined['rain_mm'].min():.1f} to "
        f"{combined['rain_mm'].max():.1f} |",
        f"| District boundary shapes | {district_count} valid | {boundaries['features']} valid ({geometry_text}) |",
        f"| PBS districts per file | {config.PBS_DISTRICT_COUNT} | {demand['districts']} |",
        f"| PBS population total | {config.PBS_POPULATION_TOTAL:,} | {demand['population_total']:,} |",
        f"| PBS tubewell total | About {config.PBS_TUBEWELLS_TOTAL_ABOUT:,} | {demand['tubewells_total']:,} |",
        "",
        "## Flags",
        "",
        "| Column | Flag | Rows |",
        "|---|---|---|",
        *flag_rows(combined),
        "",
        *completeness_lines(version),
        "",
        "## GRACE gap",
        "",
        f"`grace_gap` = 1 for {config.GRACE_GAP_FIRST_MONTH} to {config.GRACE_GAP_LAST_MONTH}: {gap_months} months "
        f"across {combined['district_id'].nunique()} districts, {gap_rows:,} rows.",
        "",
        "CLAUDE.md asks for these months to be confirmed from NASA's GLDAS-2.2 documentation. The GLDAS-2 README was "
        "read and does not name them. The months come from a review co-written by Matthew Rodell, which describes "
        '"an 11-month gap from July 2017 to May 2018 between GRACE and GRACE Follow-On" (see Sources). That the '
        "values in these months come from the model alone is an inference: neither mission was supplying data to "
        "assimilate. The README does not state it directly.",
        "",
        "## Largest month-to-month groundwater changes",
        "",
        "| District | Month | Groundwater (mm) | Change (mm) |",
        "|---|---|---:|---:|",
        *jump_rows,
        "",
        "These were kept unchanged and not flagged, because nothing shows they are errors. They are reported "
        "so they can be examined.",
        "",
        "## Limitations",
        "",
        "- Every value is an average over a whole district at about 28 km resolution, not a single-well "
        "measurement. Groundwater is stored water in mm, not depth to the water table.",
        *(["- Completeness can be proven only with v3 files. See Flags above."] if version == "v2" else []),
        "- `grace_gap` covers only the gap between the two missions. The same review also reports missing months "
        "due to battery management over 2011-2017. Those shorter months are not marked in this table.",
        method_line(version),
        "- The GeoJSON states no coordinate system. It is treated as longitude/latitude, the GeoJSON standard, and "
        "every shape falls inside Balochistan's expected extent.",
        "",
        "## Sources",
        "",
        "- README for NASA GLDAS Version 2 Data: "
        "https://hydro1.gesdisc.eosdis.nasa.gov/data/GLDAS/GLDAS_CLSM025_DA1_D.2.2/doc/README_GLDAS2.pdf",
        "- Humphrey, Rodell and Eicker, Using satellite-based terrestrial water storage data: a review (preprint, "
        "page 13): https://ntrs.nasa.gov/api/citations/20230001360/downloads/Rodell-Humphrey22_preprint2.pdf",
        "",
        "Data source: NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS.",
        "",
    ])


# --- Run everything ---

def run_cleaning():
    """Run every check, then write combined_monthly.csv and the report. Returns the combined table."""
    file_count = ensure_checksums()
    if config.SATELLITE_DIR != config.RAW_DIR:
        # A saved update is checked against the fingerprints written when it was saved; they must exist
        file_count += ensure_checksums(config.SATELLITE_DIR, config.SATELLITE_DIR / config.CHECKSUMS_FILE.name,
                                       create_if_missing=False)
    groundwater = load_monthly(config.GROUNDWATER_CSV)
    rainfall = load_monthly(config.RAINFALL_CSV)
    groundwater_version = validate_monthly(groundwater, "gws_mm", "days_in_data")
    rainfall_version = validate_monthly(rainfall, "rain_mm", "pentads_in_data")
    boundaries = validate_boundaries()
    version = check_same_version([groundwater_version, rainfall_version, boundaries["version"]])
    demand = check_demand_files()

    combined = build_combined(groundwater, rainfall)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    # A fixed line ending gives byte-identical output on every computer.
    combined.to_csv(config.COMBINED_CSV, index=False, lineterminator="\n")
    report = build_report(combined, version, file_count, boundaries, demand)
    config.DATA_QUALITY_REPORT.write_text(report, encoding="utf-8", newline="\n")
    return combined


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    result = run_cleaning()
    logger.info("Wrote %s rows to %s", f"{len(result):,}", config.COMBINED_CSV)
    logger.info("Wrote the report to %s", config.DATA_QUALITY_REPORT)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

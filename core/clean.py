import hashlib
import json
from pathlib import Path

import pandas as pd
from shapely.geometry import MultiPolygon, Polygon, shape

from core import config

COMBINED_COLUMNS = ["district_id", "district", "month", "gws_mm", "rain_mm", "grace_gap", "gws_flag", "rain_flag"]
DEMAND_COLUMNS = ["district_id", "population_2023", "tubewells_total", "pop_density_per_km2", "tubewells_per_100_km2",
                  "tubewells_estimated", "shares_pbs_figures_with", "pct_individually_owned"]
FORECAST_FILE_COLUMNS = ["district_id", "model", "month", "horizon_month", "yhat_mm", "lower_mm", "upper_mm",
                         "below_floor", "trained_until"]
FORECAST_COLUMNS = FORECAST_FILE_COLUMNS + ["run_at"]
BACKTEST_COLUMNS = ["district_id", "model", "origin", "month", "horizon_month", "predicted_mm", "lower_mm",
                    "upper_mm", "actual_mm"]
ACCURACY_COLUMNS = ["district_id", "model", "horizon_year", "rmse_mm", "mae_mm", "coverage_pct", "used_for_tuning"]


class DataValidationError(Exception):
    pass


def sha256_of_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def raw_data_files(raw_dir, checksums_file):
    updates = Path(raw_dir) / config.SATELLITE_UPDATES_DIR.name
    return sorted(path for path in Path(raw_dir).rglob("*")
                  if path.is_file() and path != Path(checksums_file) and updates not in path.parents)


def compute_checksums(raw_dir, checksums_file):
    return {path.relative_to(raw_dir).as_posix(): sha256_of_file(path)
            for path in raw_data_files(raw_dir, checksums_file)}


def ensure_checksums(raw_dir=config.RAW_DIR, checksums_file=config.CHECKSUMS_FILE, create_if_missing=True):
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


def load_monthly(path):
    return pd.read_csv(path, dtype={"district": str, "month": str})


def expected_months(last_month=None):
    return pd.period_range(config.FIRST_MONTH, last_month or config.LAST_MONTH, freq="M").astype(str)


def validate_monthly(monthly, value_column, completeness_column, last_month=None):
    if set(monthly.columns) != {"district", "gaul2_code", "month", value_column, completeness_column}:
        raise DataValidationError(f"Unexpected columns for {value_column}: {sorted(monthly.columns)}")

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


def build_flags(monthly, value_column, completeness_column, minimum_complete):
    flags = pd.Series(config.FLAG_OK, index=monthly.index, dtype=object)
    flags = flags.mask(~(monthly[completeness_column] >= minimum_complete), config.FLAG_INCOMPLETE)
    flags = flags.mask(monthly[value_column] < 0, config.FLAG_INVALID)
    return flags.mask(monthly[value_column].isna(), config.FLAG_MISSING)


def district_ids():
    return {name: position for position, name in enumerate(config.DISTRICT_NAMES, start=1)}


def build_combined(groundwater, rainfall):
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
    flags = combined[["gws_flag", "rain_flag"]]
    unusable = combined[flags.isin(config.UNUSABLE_FLAGS).any(axis=1)]
    if len(unusable):
        found = sorted(set(flags.stack()) & set(config.UNUSABLE_FLAGS))
        raise DataValidationError(
            f"{len(unusable)} rows in {', '.join(sorted(unusable['month'].unique()))} are flagged {', '.join(found)}. "
            "The later steps need whole months. Wait until the month is complete in Earth Engine, then download "
            "again.")


def validate_boundaries(path=config.DISTRICTS_GEOJSON):
    geojson = json.loads(Path(path).read_text(encoding="utf-8"))
    features = geojson["features"]
    problems = []

    stated_crs = json.dumps(geojson.get("crs", "CRS84"))
    if "CRS84" not in stated_crs and "4326" not in stated_crs:
        problems.append(f"unexpected coordinate system: {stated_crs}")

    names = [feature["properties"].get("district") for feature in features]
    if sorted(map(str, names)) != sorted(config.DISTRICT_NAMES):
        problems.append(f"district names differ: {sorted(set(map(str, names)) ^ set(config.DISTRICT_NAMES))}")
    if any(not feature["properties"].get("gaul2_code") for feature in features):
        problems.append("a district has no GAUL code")

    for name, feature in zip(names, features):
        geometry = shape(feature["geometry"])
        if not geometry.is_valid or geometry.is_empty:
            problems.append(f"invalid shape: {name}")
        elif not (config.MIN_LONGITUDE <= geometry.bounds[0] and geometry.bounds[2] <= config.MAX_LONGITUDE
                  and config.MIN_LATITUDE <= geometry.bounds[1] and geometry.bounds[3] <= config.MAX_LATITUDE):
            problems.append(f"coordinates outside Balochistan: {name}")
    if problems:
        raise DataValidationError("Boundaries: " + "; ".join(problems))


def to_multipolygon(geometry):
    return MultiPolygon([geometry]) if isinstance(geometry, Polygon) else geometry


def build_district_rows(path=config.DISTRICTS_GEOJSON):
    features = json.loads(Path(path).read_text(encoding="utf-8"))["features"]
    ids = district_ids()
    rows = []
    for feature in features:
        properties = feature["properties"]
        rows.append({
            "district_id": ids[properties["district"]],
            "name": properties["district"],
            "gaul_code": str(properties["gaul2_code"]),
            "geometry_wkt": to_multipolygon(shape(feature["geometry"])).wkt,
        })
    return sorted(rows, key=lambda row: row["district_id"])


def first_day_of_month(months):
    return pd.to_datetime(months + "-01").dt.date


def split_combined(path=config.COMBINED_CSV):
    combined = pd.read_csv(path)
    combined["month"] = first_day_of_month(combined["month"])
    groundwater = combined[["district_id", "month", "gws_mm", "grace_gap", "gws_flag"]].rename(
        columns={"gws_flag": "quality_flag"})
    rainfall = combined[["district_id", "month", "rain_mm", "rain_flag"]].rename(
        columns={"rain_flag": "quality_flag"})
    return groundwater, rainfall


def check_demand_files(population_csv=config.POPULATION_CSV, tubewells_csv=config.TUBEWELLS_CSV,
                       ownership_csv=config.OWNERSHIP_CSV):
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


def build_demand_rows(path=config.DEMAND_CSV):
    if not Path(path).exists():
        raise DataValidationError(f"{path} not found. Create it with: python -m scripts.run_pipeline")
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


def read_forecast_run(run_file=config.FORECAST_RUN_FILE):
    if not Path(run_file).exists():
        raise DataValidationError(f"{run_file} not found. Create it with: python -m scripts.run_pipeline")
    return json.loads(Path(run_file).read_text(encoding="utf-8"))


def read_result_file(path, name, must_be_filled, rows_per_district_and_model):
    if not Path(path).exists():
        raise DataValidationError(f"{path} not found. Create it with: python -m scripts.run_pipeline")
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
    forecasts = read_result_file(forecast_csv, "Forecast file", ["yhat_mm", "below_floor", "trained_until"],
                                 config.FORECAST_HORIZON_MONTHS)
    forecasts["month"] = first_day_of_month(forecasts["month"])
    forecasts["trained_until"] = first_day_of_month(forecasts["trained_until"])
    forecasts["run_at"] = pd.Timestamp(read_forecast_run(run_file)["run_at"]).tz_convert("UTC").as_unit("us")
    return forecasts[FORECAST_COLUMNS]


def build_backtest_rows(backtest_csv=config.BACKTEST_CSV):
    origins = len(config.TUNING_ORIGINS) + len(config.REPORTING_ORIGINS)
    backtest = read_result_file(backtest_csv, "Backtest file", ["predicted_mm", "actual_mm"],
                                origins * config.FORECAST_HORIZON_MONTHS)
    backtest["month"] = first_day_of_month(backtest["month"])
    backtest["origin"] = first_day_of_month(backtest["origin"])
    return backtest[BACKTEST_COLUMNS]


def build_accuracy_rows(accuracy_csv=config.ACCURACY_CSV):
    horizon_years = config.FORECAST_HORIZON_MONTHS // config.MONTHS_PER_YEAR
    kinds_of_cutoff = 2
    accuracy = read_result_file(accuracy_csv, "Accuracy file", ["rmse_mm", "mae_mm"], horizon_years * kinds_of_cutoff)
    return accuracy[ACCURACY_COLUMNS]


def run_cleaning():
    ensure_checksums()
    ensure_checksums(config.SATELLITE_DIR, config.SATELLITE_DIR / config.CHECKSUMS_FILE.name, create_if_missing=False)
    groundwater = load_monthly(config.GROUNDWATER_CSV)
    rainfall = load_monthly(config.RAINFALL_CSV)
    validate_monthly(groundwater, "gws_mm", "days_in_data")
    validate_monthly(rainfall, "rain_mm", "pentads_in_data")
    validate_boundaries()
    check_demand_files()

    combined = build_combined(groundwater, rainfall)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    combined.to_csv(config.COMBINED_CSV, index=False, lineterminator="\n")
    return combined

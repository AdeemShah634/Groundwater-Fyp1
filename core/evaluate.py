# Tests the three methods on past dates, measures their errors and makes the final forecasts.

import datetime
import hashlib
import json
import logging
from concurrent.futures import ProcessPoolExecutor
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

from core import clean, config, forecast

logger = logging.getLogger(__name__)

MODELS = [config.MODEL_SHOWN, *(model for model in config.FORECAST_MODELS if model != config.MODEL_SHOWN)]
BAND_MODELS = [model for model in MODELS if model in config.MODELS_WITH_BAND]


def to_periods(months):
    return [pd.Period(month, freq="M") for month in months]


# The first four forecasts must end before the last five start, so no month both chooses and measures a model.
def check_cutoffs(months):
    horizon = config.FORECAST_HORIZON_MONTHS
    tuning = to_periods(config.TUNING_ORIGINS)
    reporting = to_periods(config.REPORTING_ORIGINS)
    problems = []
    if max(tuning) + horizon > min(reporting):
        problems.append(f"the first group runs to {max(tuning) + horizon}, past {min(reporting)}")
    if max(reporting) + horizon > months[-1]:
        problems.append(f"the second group runs to {max(reporting) + horizon}, past {months[-1]}")
    if problems:
        raise clean.DataValidationError(f"Choose earlier test dates in core/config.py: {'; '.join(problems)}.")


def from_tuning_cutoff(rows):
    return rows["origin"].astype(str).str[:7].isin(config.TUNING_ORIGINS)


def horizon_year(horizon_month):
    return (horizon_month - 1) // config.MONTHS_PER_YEAR + 1


def backtest_district(district_id, values, origins, candidates):
    tables = []
    for origin in to_periods(origins):
        # The method sees only the months up to the test date.
        history = values.loc[:origin]
        for model, settings in candidates.items():
            for setting in settings:
                table = forecast.forecast(model, history, setting)
                table["setting"] = forecast.setting_label(model, setting)
                table["origin"] = origin
                table["actual_mm"] = values.reindex(table["month"]).to_numpy()
                tables.append(table)
    return pd.concat(tables, ignore_index=True).rename(columns={"yhat_mm": "predicted_mm"}).assign(
        district_id=district_id)


def error_summary(rows, keys):
    error = rows["predicted_mm"] - rows["actual_mm"]
    inside_band = rows["actual_mm"].between(rows["lower_mm"], rows["upper_mm"]).astype(float)
    measured = rows.assign(squared_error=error ** 2, absolute_error=error.abs(),
                           inside_band=inside_band.where(rows["lower_mm"].notna()))
    summary = measured.groupby(keys, sort=False).agg(
        rmse_mm=("squared_error", "mean"), mae_mm=("absolute_error", "mean"), coverage_pct=("inside_band", "mean"))
    summary["rmse_mm"] = np.sqrt(summary["rmse_mm"])
    summary["coverage_pct"] = summary["coverage_pct"] * 100
    return summary.reset_index()


def marked_fits(rows, keys):
    marked_rows = (~rows["clean_fit"]).groupby([rows[key] for key in keys], sort=False).sum()
    return (marked_rows // config.FORECAST_HORIZON_MONTHS).astype(int).rename("marked_fits")


def tuning_table(tuning_rows):
    candidate = ["model", "setting"]
    per_district = error_summary(tuning_rows, [*candidate, "district_id"])
    table = pd.concat([per_district.groupby(candidate, sort=False)["rmse_mm"].mean().rename("mean_rmse_mm"),
                       marked_fits(tuning_rows, candidate)], axis=1).reset_index()
    table["chosen"] = table.index.isin(table.groupby("model", sort=False)["mean_rmse_mm"].idxmin())
    return table


def chosen_settings(table):
    by_label = {(model, forecast.setting_label(model, setting)): setting
                for model, settings in forecast.CANDIDATES.items() for setting in settings}
    return {row.model: by_label[row.model, row.setting] for row in table[table["chosen"]].itertuples()
            if row.model in forecast.CANDIDATES}


def keep_chosen(tuning_rows, table):
    return tuning_rows.merge(table.loc[table["chosen"], ["model", "setting"]], on=["model", "setting"])


def accuracy_rows(backtest):
    marked = backtest.assign(horizon_year=horizon_year(backtest["horizon_month"]),
                             used_for_tuning=from_tuning_cutoff(backtest))
    rows = error_summary(marked, ["district_id", "model", "horizon_year", "used_for_tuning"])
    return rows.sort_values(["district_id", "model", "horizon_year", "used_for_tuning"],
                            ignore_index=True)[clean.ACCURACY_COLUMNS]


def below_floor(rows, column, lowest):
    return rows[column] < rows["district_id"].map(lowest)


def reported_rows(backtest):
    rows = backtest[~from_tuning_cutoff(backtest)]
    return rows.assign(horizon_year=horizon_year(rows["horizon_month"]))


def middle_district(accuracy, measure):
    reported = accuracy[~accuracy["used_for_tuning"]]
    return reported.pivot_table(index="horizon_year", columns="model", values=measure, aggfunc="median")[MODELS]


def district_errors(rows, measure="rmse_mm"):
    return error_summary(rows, ["district_id", "model"]).pivot(
        index="district_id", columns="model", values=measure)[MODELS]


def wins(errors):
    return errors.idxmin(axis=1).value_counts().reindex(MODELS, fill_value=0)


def band_coverage(reported):
    banded = reported[reported["model"].isin(BAND_MODELS)]
    return error_summary(banded, ["horizon_year", "model"]).pivot(
        index="horizon_year", columns="model", values="coverage_pct")[BAND_MODELS].sort_index()


def month_text(month):
    return f"{month:%Y-%m}"


def input_matrix(combined_csv=config.COMBINED_CSV):
    groundwater, _ = clean.split_combined(combined_csv)
    return forecast.monthly_values(groundwater)


# The models are fitted again only when the data, the settings or this code change.
def input_fingerprint(matrix):
    settings = (config.FORECAST_HORIZON_MONTHS, config.FORECAST_INTERVAL_WIDTH, config.FORECAST_MODELS,
                config.TUNING_ORIGINS, config.REPORTING_ORIGINS, config.PROPHET_CHANGEPOINT_PRIOR_SCALES,
                config.ARIMA_CANDIDATES, config.ARIMA_MAX_ITERATIONS, config.FORECAST_RANDOM_SEED)
    parts = [matrix.to_csv(lineterminator="\n"), repr(settings),
             metadata.version("prophet"),
             metadata.version("statsmodels"), Path(forecast.__file__).read_text(encoding="utf-8"),
             Path(__file__).read_text(encoding="utf-8")]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def results_are_current(fingerprint, run_file, result_files):
    if not all(Path(path).exists() for path in (run_file, *result_files)):
        return False
    return json.loads(Path(run_file).read_text(encoding="utf-8"))["fingerprint"] == fingerprint


def compute_results(pool, matrix):
    tuning_rows = forecast.map_districts(pool, backtest_district, matrix, config.TUNING_ORIGINS,
                                         forecast.CANDIDATES, label="Choosing settings")
    table = tuning_table(tuning_rows)
    chosen = chosen_settings(table)
    reporting_rows = forecast.map_districts(pool, backtest_district, matrix, config.REPORTING_ORIGINS,
                                            {model: (setting,) for model, setting in chosen.items()},
                                            label="Measuring accuracy")
    forecasts = forecast.forecast_all_districts(pool, matrix, chosen)
    forecasts["below_floor"] = below_floor(forecasts, "yhat_mm", matrix.min(axis=1))
    backtest = pd.concat([keep_chosen(tuning_rows, table), reporting_rows]).sort_values(
        ["district_id", "model", "origin", "month"], ignore_index=True)
    return backtest, accuracy_rows(backtest), forecasts, table


def save_results(backtest, accuracy, forecasts, table, fingerprint, backtest_csv, accuracy_csv, forecast_csv,
                 run_file):
    Path(backtest_csv).parent.mkdir(parents=True, exist_ok=True)
    month_text_columns = {"month": backtest["month"].astype(str), "origin": backtest["origin"].astype(str)}
    backtest.assign(**month_text_columns)[clean.BACKTEST_COLUMNS].to_csv(
        backtest_csv, index=False, lineterminator="\n")
    accuracy.to_csv(accuracy_csv, index=False, lineterminator="\n")
    forecasts.assign(month=forecasts["month"].astype(str), trained_until=forecasts["trained_until"].astype(str))[
        clean.FORECAST_FILE_COLUMNS].to_csv(forecast_csv, index=False, lineterminator="\n")
    run_record = {
        "fingerprint": fingerprint,
        "run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "chosen": dict(table.loc[table["chosen"], ["model", "setting"]].to_numpy()),
        "tuning": table.to_dict("records"),
        "marked_fits": marked_fits(pd.concat([backtest, forecasts]), ["model"]).to_dict(),
    }
    Path(run_file).write_text(json.dumps(run_record, indent=2) + "\n", encoding="utf-8", newline="\n")


def run_forecasting(combined_csv=config.COMBINED_CSV, backtest_csv=config.BACKTEST_CSV,
                    accuracy_csv=config.ACCURACY_CSV, forecast_csv=config.FORECAST_CSV,
                    run_file=config.FORECAST_RUN_FILE, force=False):
    matrix = input_matrix(combined_csv)
    check_cutoffs(matrix.columns)
    fingerprint = input_fingerprint(matrix)
    ran = force or not results_are_current(fingerprint, run_file, (backtest_csv, accuracy_csv, forecast_csv))
    if ran:
        with ProcessPoolExecutor(max_workers=config.FORECAST_WORKERS) as pool:
            backtest, accuracy, forecasts, table = compute_results(pool, matrix)
        save_results(backtest, accuracy, forecasts, table, fingerprint, backtest_csv, accuracy_csv, forecast_csv,
                     run_file)
    else:
        logger.info("Nothing has changed, so the saved forecasts are kept.")
    return ran

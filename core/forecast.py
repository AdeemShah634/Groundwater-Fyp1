import contextlib
import logging
import time
import warnings
from concurrent.futures import as_completed

logging.getLogger("cmdstanpy").disabled = True
logging.getLogger("prophet.plot").disabled = True

import numpy as np
import pandas as pd
from prophet import Prophet
from statsmodels.tools.sm_exceptions import ConvergenceWarning, EstimationWarning
from statsmodels.tsa.arima.model import ARIMA

from core import analysis, clean, config

logger = logging.getLogger(__name__)

CANDIDATES = {
    config.MODEL_PROPHET: config.PROPHET_CHANGEPOINT_PRIOR_SCALES,
    config.MODEL_ARIMA: config.ARIMA_CANDIDATES,
    config.MODEL_SEASONAL_NAIVE: (None,),
    config.MODEL_AVERAGE_YEAR: (None,),
}


def monthly_values(table, column="gws_mm"):
    matrix = analysis.monthly_matrix(table, column)
    if matrix.isna().any(axis=None):
        empty = matrix.index[matrix.isna().any(axis=1)].tolist()
        raise clean.DataValidationError(f"Forecasting needs every month: empty values for district_id {empty}")
    return matrix


def future_months(history, horizon):
    return pd.period_range(history.index[-1] + 1, periods=horizon, freq="M")


def setting_label(model, setting):
    if model == config.MODEL_PROPHET:
        return f"changepoint_prior_scale={setting:g}"
    if model == config.MODEL_ARIMA:
        order, seasonal_order, constant = setting
        return f"{order}{seasonal_order}".replace(" ", "") + (" with constant" if constant == "c" else "")
    return "none"


def forecast_table(yhat, lower=np.nan, upper=np.nan, clean_fit=True):
    return pd.DataFrame({"yhat_mm": np.asarray(yhat, dtype=float), "lower_mm": lower, "upper_mm": upper,
                         "clean_fit": clean_fit})


@contextlib.contextmanager
def library_warnings(logger_name):
    collected = []
    handler = logging.Handler(level=logging.WARNING)
    handler.emit = collected.append
    library_logger = logging.getLogger(logger_name)
    was_propagating = library_logger.propagate
    library_logger.addHandler(handler)
    library_logger.propagate = False
    try:
        yield collected
    finally:
        library_logger.removeHandler(handler)
        library_logger.propagate = was_propagating


def fitted_prophet(history, changepoint_prior_scale):
    model = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False,
                    interval_width=config.FORECAST_INTERVAL_WIDTH, changepoint_prior_scale=changepoint_prior_scale)
    with library_warnings("prophet") as fit_warnings:
        model.fit(pd.DataFrame({"ds": history.index.to_timestamp(), "y": history.to_numpy()}))
    return model, not fit_warnings


def prophet_forecast(history, horizon, changepoint_prior_scale):
    model, clean_fit = fitted_prophet(history, changepoint_prior_scale)
    future = model.make_future_dataframe(periods=horizon, freq="MS", include_history=False)
    np.random.seed(config.FORECAST_RANDOM_SEED)
    predicted = model.predict(future)
    return forecast_table(predicted["yhat"], predicted["yhat_lower"].to_numpy(), predicted["yhat_upper"].to_numpy(),
                          clean_fit=clean_fit)


def fit_arima(history, candidate, vague_start=False):
    order, seasonal_order, constant = candidate
    model = ARIMA(history.to_numpy(), order=order, seasonal_order=seasonal_order, trend=constant)
    if vague_start:
        model.initialize_approximate_diffuse()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        warnings.filterwarnings("ignore", message=".*Using zeros as starting parameters", category=EstimationWarning)
        return model.fit(method_kwargs={"maxiter": config.ARIMA_MAX_ITERATIONS})


def fitted_arima(history, candidate):
    try:
        result = fit_arima(history, candidate)
        standard_start = True
    except np.linalg.LinAlgError:
        result = fit_arima(history, candidate, vague_start=True)
        standard_start = False
    return result, standard_start and bool(result.mle_retvals["converged"])


def arima_forecast(history, horizon, candidate):
    result, clean_fit = fitted_arima(history, candidate)
    prediction = result.get_forecast(horizon)
    band = prediction.conf_int(alpha=1 - config.FORECAST_INTERVAL_WIDTH)
    return forecast_table(prediction.predicted_mean, band[:, 0], band[:, 1], clean_fit=clean_fit)


def average_year_forecast(history, horizon, setting=None):
    by_calendar_month = history.groupby(history.index.month)
    tail = (1 - config.FORECAST_INTERVAL_WIDTH) / 2
    future = future_months(history, horizon).month
    return forecast_table(by_calendar_month.mean().loc[future].to_numpy(),
                          by_calendar_month.quantile(tail).loc[future].to_numpy(),
                          by_calendar_month.quantile(1 - tail).loc[future].to_numpy())


def seasonal_naive_forecast(history, horizon, setting=None):
    last_year = history.to_numpy()[-config.MONTHS_PER_YEAR:]
    return forecast_table(np.resize(last_year, horizon))


FORECASTERS = {
    config.MODEL_PROPHET: prophet_forecast,
    config.MODEL_ARIMA: arima_forecast,
    config.MODEL_SEASONAL_NAIVE: seasonal_naive_forecast,
    config.MODEL_AVERAGE_YEAR: average_year_forecast,
}


def forecast(model, history, setting, horizon=config.FORECAST_HORIZON_MONTHS):
    table = FORECASTERS[model](history, horizon, setting)
    table["model"] = model
    table["month"] = future_months(history, horizon)
    table["horizon_month"] = range(1, horizon + 1)
    return table


def map_districts(pool, task, matrix, *arguments, label):
    started = time.perf_counter()
    futures = [pool.submit(task, district_id, values, *arguments) for district_id, values in matrix.iterrows()]
    tables = []
    for finished, future in enumerate(as_completed(futures), start=1):
        tables.append(future.result())
        logger.info("%s: %d of %d districts done after %.0f seconds", label, finished, len(futures),
                    time.perf_counter() - started)
    return pd.concat(tables, ignore_index=True)


def forecast_district(district_id, values, chosen):
    tables = [forecast(model, values, setting) for model, setting in chosen.items()]
    return pd.concat(tables, ignore_index=True).assign(district_id=district_id, trained_until=values.index[-1])


def forecast_all_districts(pool, matrix, chosen):
    rows = map_districts(pool, forecast_district, matrix, chosen, label="Final forecast")
    return rows.sort_values(["district_id", "model", "month"], ignore_index=True)

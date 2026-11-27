"""The forecasting methods: the two forecasting models, ARIMA and Prophet, and the two yardsticks a model must beat,
seasonal-naive and the normal year (the average year).

One district's past values go in, the forecast for the months after them comes out. No database code here.
Nothing here knows about backtests: core/evaluate.py decides which months a model is allowed to see.
"""

import contextlib
import logging
import time
import warnings
from concurrent.futures import as_completed

# Prophet's fitting engine (cmdstanpy) logs two lines for every fit, and Prophet logs once that plotly, a charting
# library this project does not use, is absent. They would bury the progress messages, so both are switched off
# before Prophet is imported. Prophet's own warnings about a failed fit are not affected.
logging.getLogger("cmdstanpy").disabled = True
logging.getLogger("prophet.plot").disabled = True

import numpy as np
import pandas as pd
from prophet import Prophet
from statsmodels.tools.sm_exceptions import ConvergenceWarning, EstimationWarning
from statsmodels.tsa.arima.model import ARIMA

from core import analysis, clean, config

logger = logging.getLogger(__name__)

# Every setting tried for each model. The two yardsticks, seasonal-naive and the average year, have nothing to choose.
CANDIDATES = {
    config.MODEL_PROPHET: config.PROPHET_CHANGEPOINT_PRIOR_SCALES,
    config.MODEL_ARIMA: config.ARIMA_CANDIDATES,
    config.MODEL_SEASONAL_NAIVE: (None,),
    config.MODEL_AVERAGE_YEAR: (None,),
}


# --- Arranging the data ---

def monthly_values(table, column="gws_mm"):
    """Take the groundwater (or, with column="rain_mm", the rainfall) table; return one row per district and one
    column per month, oldest first.

    The models would each treat an empty month in their own way, so an empty value stops the run
    here instead of being filled in quietly.
    """
    matrix = analysis.monthly_matrix(table, column)
    if matrix.isna().any(axis=None):
        empty = matrix.index[matrix.isna().any(axis=1)].tolist()
        raise clean.DataValidationError(f"Forecasting needs every month: empty values for district_id {empty}")
    return matrix


def future_months(history, horizon):
    """Take a district's values in month order and a number of months; return the months that follow, in order."""
    return pd.period_range(history.index[-1] + 1, periods=horizon, freq="M")


def setting_label(model, setting):
    """Take a model and one of its settings; return the text that names the setting in results and reports."""
    if model == config.MODEL_PROPHET:
        return f"changepoint_prior_scale={setting:g}"
    if model == config.MODEL_ARIMA:
        order, seasonal_order, constant = setting
        return f"{order}{seasonal_order}".replace(" ", "") + (" with constant" if constant == "c" else "")
    return "none"


def forecast_table(yhat, lower=np.nan, upper=np.nan, clean_fit=True):
    """Take a forecast and, if the model gives one, its band; return them as a table with the same columns for all.

    clean_fit is False when the fitting did not go the standard way. Such a forecast is kept and marked,
    so it can be counted and reported instead of being dropped.
    """
    return pd.DataFrame({"yhat_mm": np.asarray(yhat, dtype=float), "lower_mm": lower, "upper_mm": upper,
                         "clean_fit": clean_fit})


@contextlib.contextmanager
def library_warnings(logger_name):
    """Collect the warnings a library logs inside this block, instead of letting each one be printed."""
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


# --- The fitted models ---

def fitted_prophet(history, changepoint_prior_scale):
    """Take a district's values in month order and a setting; return (Prophet fitted to them, whether the fit was
    clean).

    Prophet fits a trend line that may bend, plus a pattern that repeats every year.
    changepoint_prior_scale sets how freely the trend may bend. A fit is marked if Prophet logs a warning
    during it, for example when its first fitting method fails and it falls back on its second.
    """
    model = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False,
                    interval_width=config.FORECAST_INTERVAL_WIDTH, changepoint_prior_scale=changepoint_prior_scale)
    with library_warnings("prophet") as fit_warnings:
        model.fit(pd.DataFrame({"ds": history.index.to_timestamp(), "y": history.to_numpy()}))
    return model, not fit_warnings


def prophet_forecast(history, horizon, changepoint_prior_scale):
    """Take a district's values in month order; return Prophet's forecast and its 80% band."""
    model, clean_fit = fitted_prophet(history, changepoint_prior_scale)
    future = model.make_future_dataframe(periods=horizon, freq="MS", include_history=False)
    np.random.seed(config.FORECAST_RANDOM_SEED)  # Prophet builds its band from random samples
    predicted = model.predict(future)
    return forecast_table(predicted["yhat"], predicted["yhat_lower"].to_numpy(), predicted["yhat_upper"].to_numpy(),
                          clean_fit=clean_fit)


def fit_arima(history, candidate, vague_start=False):
    """Take a district's values and an ARIMA candidate; return the fitted model.

    statsmodels' ARIMA class estimates a constant as the series' long-run average itself. The older SARIMAX
    class estimates an intercept instead, which was far less steady here: in the Part 5 trial 31 of 350 such
    fits broke down or stopped early, against none of 350 this way.
    """
    order, seasonal_order, constant = candidate
    model = ARIMA(history.to_numpy(), order=order, seasonal_order=seasonal_order, trend=constant)
    if vague_start:
        model.initialize_approximate_diffuse()
    with warnings.catch_warnings():
        # A fit that stops early is counted through clean_fit instead of being printed once per fit. The other
        # warning only says the library replaced its first guess at the starting values with zeros.
        warnings.simplefilter("ignore", ConvergenceWarning)
        warnings.filterwarnings("ignore", message=".*Using zeros as starting parameters", category=EstimationWarning)
        return model.fit(method_kwargs={"maxiter": config.ARIMA_MAX_ITERATIONS})


def fitted_arima(history, candidate):
    """Take a district's values and an ARIMA candidate; return (the fitted model, whether the fit was clean).

    The fit is marked as not clean if it stops before settling, or if it had to be started the second way.
    """
    try:
        result = fit_arima(history, candidate)
        standard_start = True
    except np.linalg.LinAlgError:
        # The model's exact starting state cannot be worked out when a fit drifts to the edge of what the model
        # allows. A deliberately vague starting state always can, so the same model is fitted again from that.
        result = fit_arima(history, candidate, vague_start=True)
        standard_start = False
    return result, standard_start and bool(result.mle_retvals["converged"])


def arima_forecast(history, horizon, candidate):
    """Take a district's values in month order; return the seasonal ARIMA forecast and its 80% band.

    ARIMA predicts each month from the months just before it and from the same month a year earlier.
    """
    result, clean_fit = fitted_arima(history, candidate)
    prediction = result.get_forecast(horizon)
    # The library's own prediction interval: how far the real value may stray, given the model's past misses
    band = prediction.conf_int(alpha=1 - config.FORECAST_INTERVAL_WIDTH)
    return forecast_table(prediction.predicted_mean, band[:, 0], band[:, 1], clean_fit=clean_fit)


# --- The yardsticks ---

def average_year_forecast(history, horizon, setting=None):
    """Take a district's values in month order; return each calendar month's average over the history, repeated: the
    normal year.

    The band runs from that calendar month's 10th to its 90th percentile in the history: the range that held
    8 in 10 of its past values. Nothing is fitted, so the forecast is never marked.
    """
    by_calendar_month = history.groupby(history.index.month)
    tail = (1 - config.FORECAST_INTERVAL_WIDTH) / 2
    future = future_months(history, horizon).month
    return forecast_table(by_calendar_month.mean().loc[future].to_numpy(),
                          by_calendar_month.quantile(tail).loc[future].to_numpy(),
                          by_calendar_month.quantile(1 - tail).loc[future].to_numpy())


def seasonal_naive_forecast(history, horizon, setting=None):
    """Take a district's values in month order; return the forecast that repeats the last year, month for month."""
    last_year = history.to_numpy()[-config.MONTHS_PER_YEAR:]
    return forecast_table(np.resize(last_year, horizon))


FORECASTERS = {
    config.MODEL_PROPHET: prophet_forecast,
    config.MODEL_ARIMA: arima_forecast,
    config.MODEL_SEASONAL_NAIVE: seasonal_naive_forecast,
    config.MODEL_AVERAGE_YEAR: average_year_forecast,
}


def forecast(model, history, setting, horizon=config.FORECAST_HORIZON_MONTHS):
    """Take a model's name, a district's past values and the model's setting; return one row per future month.

    horizon_month counts the months after the last one in the history, starting at 1.
    """
    table = FORECASTERS[model](history, horizon, setting)
    table["model"] = model
    table["month"] = future_months(history, horizon)
    table["horizon_month"] = range(1, horizon + 1)
    return table


# --- All districts ---

def map_districts(pool, task, matrix, *arguments, label):
    """Take a pool of workers and a task; run the task once per district; return every district's rows together.

    Districts do not depend on each other, so several are fitted at the same time. Progress is logged as
    each one finishes, and the rows come back in the order the districts finished.
    """
    started = time.perf_counter()
    futures = [pool.submit(task, district_id, values, *arguments) for district_id, values in matrix.iterrows()]
    tables = []
    for finished, future in enumerate(as_completed(futures), start=1):
        tables.append(future.result())
        logger.info("%s: %d of %d districts done after %.0f seconds", label, finished, len(futures),
                    time.perf_counter() - started)
    return pd.concat(tables, ignore_index=True)


def forecast_district(district_id, values, chosen):
    """Take one district's whole record and {model: chosen setting}; return its forecast rows for those models."""
    tables = [forecast(model, values, setting) for model, setting in chosen.items()]
    return pd.concat(tables, ignore_index=True).assign(district_id=district_id, trained_until=values.index[-1])


def forecast_all_districts(pool, matrix, chosen):
    """Take every district's whole record and each model's chosen setting; return the forecast rows, sorted.

    Each model is trained on all the months there are, then forecasts the months after the newest one.
    """
    rows = map_districts(pool, forecast_district, matrix, chosen, label="Final forecast")
    return rows.sort_values(["district_id", "model", "month"], ignore_index=True)

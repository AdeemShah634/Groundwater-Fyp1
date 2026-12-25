# Tests the three forecasting methods.

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import pytest

from core import clean, config, forecast

SETTINGS = {"prophet": 0.05, "arima": config.ARIMA_CANDIDATES[1]}


def monthly_series(values):
    return pd.Series(np.asarray(values, dtype=float), index=pd.period_range("2003-02", periods=len(values), freq="M"))


# The same pattern every year, 11 mm from its lowest to its highest month.
def yearly_cycle(months):
    return 500 + np.resize([5.0, 9, 2, 7, 1, 8, 3, 6, 4, 0, 10, 11], months)


def noisy_history():
    return monthly_series(yearly_cycle(120) + np.random.default_rng(7).normal(0, 0.2, 120))


def test_missing_month_stops_forecast():
    table = pd.DataFrame({"district_id": 2, "month": ["2003-02-01", "2003-03-01", "2003-05-01"], "gws_mm": 1.0})
    with pytest.raises(clean.DataValidationError, match=r"district_id \[2\]"):
        forecast.monthly_values(table)


def test_naive_repeats_last_year():
    table = forecast.forecast("seasonal_naive", monthly_series(range(30)), None, horizon=26)
    assert table["yhat_mm"].tolist() == [*range(18, 30), *range(18, 30), 18, 19]
    assert table[["lower_mm", "upper_mm"]].isna().all(axis=None)


def test_forecast_covers_next_sixty_months():
    table = forecast.forecast("seasonal_naive", monthly_series(range(24)), None)
    assert (str(table["month"].iloc[0]), str(table["month"].iloc[-1])) == ("2005-02", "2010-01")
    assert table["horizon_month"].tolist() == list(range(1, 61))


@pytest.mark.parametrize("model", SETTINGS)
def test_models_follow_known_cycle(model):
    table = forecast.forecast(model, noisy_history(), SETTINGS[model], horizon=24)
    assert np.abs(table["yhat_mm"] - yearly_cycle(144)[120:]).max() < 0.6
    assert table["clean_fit"].all()


@pytest.mark.parametrize("model", SETTINGS)
def test_range_surrounds_the_forecast(model, monkeypatch):
    wide = forecast.forecast(model, noisy_history(), SETTINGS[model], horizon=24)
    assert (wide["lower_mm"] < wide["yhat_mm"]).all() and (wide["yhat_mm"] < wide["upper_mm"]).all()
    monkeypatch.setattr(config, "FORECAST_INTERVAL_WIDTH", 0.5)
    narrow = forecast.forecast(model, noisy_history(), SETTINGS[model], horizon=24)
    assert (narrow["upper_mm"] - narrow["lower_mm"] < wide["upper_mm"] - wide["lower_mm"]).all()


def test_early_stop_is_marked(monkeypatch):
    monkeypatch.setattr(config, "ARIMA_MAX_ITERATIONS", 1)
    table = forecast.forecast("arima", noisy_history(), SETTINGS["arima"], horizon=12)
    assert not table["clean_fit"].any()
    assert table["yhat_mm"].notna().all()


def test_every_district_gets_forecasts():
    history = noisy_history()
    matrix = pd.DataFrame([history, history + 100], index=[1, 2])
    with ThreadPoolExecutor(max_workers=1) as pool:
        rows = forecast.forecast_all_districts(pool, matrix, {**SETTINGS, "seasonal_naive": None})
    assert rows.groupby(["district_id", "model"]).size().tolist() == [60] * 6
    assert {str(month) for month in rows["trained_until"]} == {"2013-01"}

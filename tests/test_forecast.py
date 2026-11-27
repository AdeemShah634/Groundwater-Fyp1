"""Tests for core/forecast.py. No database is needed here.

The expected numbers are worked out by hand, or come from made-up series whose future is known exactly.
"""

import logging
import math
import warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import pytest

from core import clean, config, forecast

# A made-up yearly cycle, so a test can tell one calendar month from another
YEARLY_CYCLE = [5, 9, 2, 7, 1, 8, 3, 6, 4, 0, 10, 11]
SEASONAL_DIFFERENCE_ONLY = ((1, 0, 0), (0, 1, 1, 12), "n")
NO_DIFFERENCING_WITH_CONSTANT = ((1, 0, 0), (1, 0, 0, 12), "c")


def monthly_series(values, first_month="2003-02"):
    """Make one district's values indexed by month, as forecast.monthly_values gives them."""
    return pd.Series(np.asarray(values, dtype=float), index=pd.period_range(first_month, periods=len(values), freq="M"))


def noise(count, size, seed=7):
    """Return made-up measurement noise that is the same on every run."""
    return np.random.default_rng(seed).normal(0, size, count)


def trend_and_cycle(count, first_position=0):
    """Return a falling straight line plus a smooth yearly wave: a series whose future is known exactly."""
    position = np.arange(first_position, first_position + count)
    return 500 - 0.5 * position + 10 * np.sin(2 * math.pi * position / 12)


def groundwater_table(values_by_district):
    """Make a groundwater table for several districts, shaped like the one clean.split_combined returns."""
    tables = []
    for district_id, values in values_by_district.items():
        months = pd.period_range("2003-02", periods=len(values), freq="M")
        tables.append(pd.DataFrame({"district_id": district_id, "gws_mm": values,
                                    "month": [month.to_timestamp().date() for month in months]}))
    return pd.concat(tables, ignore_index=True)


def last_value_forecast(history, horizon, setting):
    """A stand-in model that is instant to run: it repeats the last value and records the setting it was given."""
    return forecast.forecast_table(np.full(horizon, history.iloc[-1]), lower=setting, upper=setting)


@pytest.fixture
def stand_in_models(monkeypatch):
    """Replace the real models with the instant stand-in, so a test of the plumbing takes no time."""
    for model in config.FORECAST_MODELS:
        monkeypatch.setitem(forecast.FORECASTERS, model, last_value_forecast)


# --- Arranging the data ---

def test_monthly_values_gives_one_row_per_district_and_one_column_per_month():
    matrix = forecast.monthly_values(groundwater_table({1: [1.0, 2.0, 3.0], 2: [4.0, 5.0, 6.0]}))
    assert matrix.index.tolist() == [1, 2]
    assert [str(month) for month in matrix.columns] == ["2003-02", "2003-03", "2003-04"]
    assert matrix.loc[2].tolist() == [4.0, 5.0, 6.0]


def test_an_empty_month_stops_the_run_and_names_the_district():
    table = groundwater_table({1: [1.0, 2.0, 3.0], 2: [4.0, float("nan"), 6.0]})
    with pytest.raises(clean.DataValidationError, match=r"empty values for district_id \[2\]"):
        forecast.monthly_values(table)


def test_a_month_absent_from_the_table_also_stops_the_run():
    table = groundwater_table({1: [1.0, 2.0, 3.0]}).drop(index=1)
    with pytest.raises(clean.DataValidationError, match="empty values"):
        forecast.monthly_values(table)


def test_the_real_data_has_every_month_for_every_district():
    groundwater, _ = clean.split_combined()
    matrix = forecast.monthly_values(groundwater)
    assert matrix.shape == (35, len(clean.expected_months()))
    assert str(matrix.columns[0]) == config.FIRST_MONTH
    assert str(matrix.columns[-1]) == config.LAST_MONTH


# --- Settings ---

def test_setting_labels_read_plainly():
    assert forecast.setting_label(config.MODEL_PROPHET, 0.05) == "changepoint_prior_scale=0.05"
    assert forecast.setting_label(config.MODEL_PROPHET, 0.001) == "changepoint_prior_scale=0.001"
    assert forecast.setting_label(config.MODEL_ARIMA, SEASONAL_DIFFERENCE_ONLY) == "(1,0,0)(0,1,1,12)"
    assert forecast.setting_label(config.MODEL_ARIMA, NO_DIFFERENCING_WITH_CONSTANT) == (
        "(1,0,0)(1,0,0,12) with constant")
    assert forecast.setting_label(config.MODEL_SEASONAL_NAIVE, None) == "none"
    assert forecast.setting_label(config.MODEL_AVERAGE_YEAR, None) == "none"


@pytest.mark.parametrize("model", config.FORECAST_MODELS)
def test_no_two_candidates_of_a_model_share_a_label(model):
    """Results are grouped by label, so two candidates with one label would be scored as a single candidate."""
    labels = [forecast.setting_label(model, setting) for setting in forecast.CANDIDATES[model]]
    assert len(set(labels)) == len(labels)


def test_the_candidates_include_prophets_default_setting():
    assert 0.05 in config.PROPHET_CHANGEPOINT_PRIOR_SCALES


# --- Seasonal-naive ---

def test_seasonal_naive_repeats_the_last_twelve_values_in_order():
    history = monthly_series(range(30))  # The last year is 18, 19, ..., 29
    table = forecast.seasonal_naive_forecast(history, 26)
    assert table["yhat_mm"].tolist() == [*range(18, 30), *range(18, 30), 18, 19]


def test_seasonal_naive_gives_each_month_the_value_of_the_same_month_last_year():
    """Every value is its own calendar month number, so a forecast shifted by even one month would be caught."""
    months = pd.period_range("2003-02", periods=40, freq="M")
    history = pd.Series([float(month.month) for month in months], index=months)
    table = forecast.forecast(config.MODEL_SEASONAL_NAIVE, history, None)
    assert table["yhat_mm"].tolist() == [float(month.month) for month in table["month"]]


def test_seasonal_naive_has_no_band_and_is_never_marked():
    table = forecast.seasonal_naive_forecast(monthly_series(range(24)), 12)
    assert table["lower_mm"].isna().all() and table["upper_mm"].isna().all()
    assert table["clean_fit"].all()


# --- One forecast ---

def test_forecast_months_start_right_after_the_history():
    history = monthly_series(range(24), first_month="2003-02")  # Ends in 2005-01
    table = forecast.forecast(config.MODEL_SEASONAL_NAIVE, history, None, horizon=5)
    assert [str(month) for month in table["month"]] == ["2005-02", "2005-03", "2005-04", "2005-05", "2005-06"]
    assert table["horizon_month"].tolist() == [1, 2, 3, 4, 5]
    assert (table["model"] == config.MODEL_SEASONAL_NAIVE).all()


def test_the_default_horizon_is_sixty_months():
    table = forecast.forecast(config.MODEL_SEASONAL_NAIVE, monthly_series(range(24)), None)
    assert len(table) == 60
    assert table["horizon_month"].tolist() == list(range(1, 61))


# --- Prophet ---

def test_prophet_continues_a_known_trend_and_yearly_cycle():
    """The series is an exact straight line plus an exact yearly wave, so the right forecast is known."""
    history = monthly_series(trend_and_cycle(120))
    table = forecast.prophet_forecast(history, 24, 0.05)
    truth = trend_and_cycle(24, first_position=120)
    assert np.abs(table["yhat_mm"] - truth).max() < 0.5


def test_prophets_band_surrounds_its_forecast():
    history = monthly_series(trend_and_cycle(120) + noise(120, 2.0))
    table = forecast.prophet_forecast(history, 24, 0.05)
    assert (table["lower_mm"] < table["yhat_mm"]).all()
    assert (table["yhat_mm"] < table["upper_mm"]).all()


def test_prophet_gives_exactly_the_same_forecast_and_band_on_every_run():
    history = monthly_series(trend_and_cycle(120) + noise(120, 2.0))
    pd.testing.assert_frame_equal(forecast.prophet_forecast(history, 24, 0.05),
                                  forecast.prophet_forecast(history, 24, 0.05))


def test_prophets_band_is_the_width_set_in_config(monkeypatch):
    """A 50% band must be narrower than the 80% one, which proves the setting reaches Prophet."""
    history = monthly_series(trend_and_cycle(120) + noise(120, 2.0))
    wide = forecast.prophet_forecast(history, 24, 0.05)
    monkeypatch.setattr(config, "FORECAST_INTERVAL_WIDTH", 0.50)
    narrow = forecast.prophet_forecast(history, 24, 0.05)
    assert ((narrow["upper_mm"] - narrow["lower_mm"]) < (wide["upper_mm"] - wide["lower_mm"])).all()


def test_a_freer_trend_follows_a_recent_turn_that_a_stiff_trend_averages_out():
    """Eight years of rising, then two of falling: only a trend that is free to bend carries the fall forward."""
    position = np.arange(120)
    values = np.where(position < 96, 400 + position, 496 - 2 * (position - 96)) + noise(120, 1.0)
    history = monthly_series(values)
    stiff = forecast.prophet_forecast(history, 24, 0.001)
    free = forecast.prophet_forecast(history, 24, 0.5)
    assert free["yhat_mm"].iloc[-1] < values[-1] < stiff["yhat_mm"].iloc[-1]


def test_a_normal_prophet_fit_is_not_marked():
    table = forecast.prophet_forecast(monthly_series(trend_and_cycle(120) + noise(120, 2.0)), 12, 0.05)
    assert table["clean_fit"].all()


def test_a_prophet_fit_that_logs_a_warning_is_marked(monkeypatch):
    """Prophet warns through its own logger when its first fitting method fails; the same route is used here."""
    real_fit = forecast.Prophet.fit

    def fit_with_warning(model, frame):
        logging.getLogger("prophet.models").warning("Optimization terminated abnormally. Falling back to Newton.")
        return real_fit(model, frame)

    monkeypatch.setattr(forecast.Prophet, "fit", fit_with_warning)
    table = forecast.prophet_forecast(monthly_series(trend_and_cycle(120) + noise(120, 2.0)), 12, 0.05)
    assert not table["clean_fit"].any()
    assert table["yhat_mm"].notna().all()


def test_library_warnings_are_collected_instead_of_printed_and_the_logger_is_left_as_it_was(caplog):
    library_logger = logging.getLogger("made_up_library")
    with forecast.library_warnings("made_up_library") as collected:
        library_logger.info("progress")
        library_logger.warning("first")
        logging.getLogger("made_up_library.part").warning("second")
    assert [record.getMessage() for record in collected] == ["first", "second"]
    assert caplog.records == []  # Nothing reached the place where log messages are normally shown
    assert library_logger.handlers == [] and library_logger.propagate

    library_logger.warning("after the block")
    assert [record.getMessage() for record in caplog.records] == ["after the block"]
    assert len(collected) == 2


# --- ARIMA ---

def test_arima_continues_a_yearly_cycle():
    cycle = np.resize(np.array(YEARLY_CYCLE, dtype=float), 144)
    history = monthly_series(500 + cycle[:120] + noise(120, 0.2))
    table = forecast.arima_forecast(history, 24, SEASONAL_DIFFERENCE_ONLY)
    assert np.abs(table["yhat_mm"] - (500 + cycle[120:])).max() < 0.5
    assert table["clean_fit"].all()


def test_arimas_band_surrounds_its_forecast_and_widens_with_time():
    """The noise is 0.2 mm, so a band meant to hold 80% of real values is a fraction of a mm wide at first."""
    cycle = np.resize(np.array(YEARLY_CYCLE, dtype=float), 120)
    table = forecast.arima_forecast(monthly_series(500 + cycle + noise(120, 0.2)), 24, SEASONAL_DIFFERENCE_ONLY)
    width = table["upper_mm"] - table["lower_mm"]
    assert (table["lower_mm"] < table["yhat_mm"]).all() and (table["yhat_mm"] < table["upper_mm"]).all()
    assert 0.2 < width.iloc[0] < 1.5
    assert width.iloc[-1] > width.iloc[0]


def test_arimas_band_is_the_width_set_in_config(monkeypatch):
    """A 50% band must be narrower than the 80% one, which proves the setting reaches ARIMA."""
    cycle = np.resize(np.array(YEARLY_CYCLE, dtype=float), 120)
    history = monthly_series(500 + cycle + noise(120, 0.2))
    wide = forecast.arima_forecast(history, 24, SEASONAL_DIFFERENCE_ONLY)
    monkeypatch.setattr(config, "FORECAST_INTERVAL_WIDTH", 0.50)
    narrow = forecast.arima_forecast(history, 24, SEASONAL_DIFFERENCE_ONLY)
    assert ((narrow["upper_mm"] - narrow["lower_mm"]) < (wide["upper_mm"] - wide["lower_mm"])).all()
    pd.testing.assert_series_equal(narrow["yhat_mm"], wide["yhat_mm"])


def test_arima_with_a_constant_returns_to_the_long_run_average():
    """The last value is far above the average of 500; five years on, the forecast is back near 500."""
    values = 500 + noise(240, 3.0)
    values[-1] = 530
    table = forecast.arima_forecast(monthly_series(values), 60, NO_DIFFERENCING_WITH_CONSTANT)
    assert abs(table["yhat_mm"].iloc[-1] - 500) < 1.0


def test_an_arima_fit_that_stops_early_is_marked_and_does_not_print_a_warning(monkeypatch):
    monkeypatch.setattr(config, "ARIMA_MAX_ITERATIONS", 1)
    cycle = np.resize(np.array(YEARLY_CYCLE, dtype=float), 120)
    history = monthly_series(500 + cycle + noise(120, 0.2))
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # Any warning that escapes becomes an error here
        table = forecast.arima_forecast(history, 12, SEASONAL_DIFFERENCE_ONLY)
    assert not table["clean_fit"].any()
    assert table["yhat_mm"].notna().all()


def test_an_arima_fit_that_breaks_down_is_started_the_second_way_and_marked(monkeypatch):
    """The standard start is made to fail here, as it did for six real fits in the Part 5 trial."""
    real_fit = forecast.fit_arima
    starts = []

    def fit_that_breaks_down_first(history, candidate, vague_start=False):
        starts.append(vague_start)
        if not vague_start:
            raise np.linalg.LinAlgError("Schur decomposition solver error.")
        return real_fit(history, candidate, vague_start=True)

    monkeypatch.setattr(forecast, "fit_arima", fit_that_breaks_down_first)
    history = monthly_series(500 + noise(240, 3.0))
    table = forecast.arima_forecast(history, 60, NO_DIFFERENCING_WITH_CONSTANT)
    assert starts == [False, True]
    assert not table["clean_fit"].any()
    assert np.isfinite(table["yhat_mm"]).all()
    assert abs(table["yhat_mm"].iloc[-1] - 500) < 1.0  # The second start still gives a sensible forecast


def test_the_real_fit_that_broke_down_in_the_trial_gives_a_forecast():
    """Awaran at the 2017-05 cut-off stopped the first trial run with a LinAlgError."""
    groundwater, _ = clean.split_combined()
    awaran = forecast.monthly_values(groundwater).loc[clean.district_ids()["Awaran"]]
    table = forecast.arima_forecast(awaran.loc[:"2017-05"], 60, NO_DIFFERENCING_WITH_CONSTANT)
    assert len(table) == 60
    assert np.isfinite(table["yhat_mm"]).all()
    assert table["yhat_mm"].between(awaran.min() - 50, awaran.max() + 50).all()


# --- Normal year (the average year, a yardstick since BUILD_PLAN_V3) ---

def test_the_average_year_gives_each_calendar_months_average_and_its_10th_to_90th_percentile():
    """Three years in which every January is 101, 102 and 103, every February 201, 202 and 203, and so on."""
    months = pd.period_range("2003-01", periods=36, freq="M")
    history = pd.Series([100.0 * month.month + (month.year - 2002) for month in months], index=months)
    table = forecast.forecast(config.MODEL_AVERAGE_YEAR, history, None, horizon=14)
    calendar = [month.month for month in table["month"]]
    assert table["yhat_mm"].tolist() == pytest.approx([100.0 * month + 2 for month in calendar])
    # Worked out as numpy's percentile does: the 10th of 1, 2, 3 is 1.2 and the 90th is 2.8
    assert table["lower_mm"].tolist() == pytest.approx([100.0 * month + 1.2 for month in calendar])
    assert table["upper_mm"].tolist() == pytest.approx([100.0 * month + 2.8 for month in calendar])
    assert table["clean_fit"].all()


# --- All districts ---

def test_map_districts_runs_the_task_once_per_district_with_its_own_values():
    matrix = forecast.monthly_values(groundwater_table({1: [1.0, 2.0], 2: [3.0, 4.0], 3: [5.0, 6.0]}))

    def task(district_id, values, added):
        return pd.DataFrame({"district_id": [district_id], "total": [values.sum() + added]})

    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = forecast.map_districts(pool, task, matrix, 100, label="Test")
    assert sorted(rows.itertuples(index=False, name=None)) == [(1, 103.0), (2, 107.0), (3, 111.0)]


@pytest.mark.usefixtures("stand_in_models")
def test_final_forecasts_cover_every_district_model_and_month():
    matrix = forecast.monthly_values(groundwater_table({1: np.arange(30.0), 2: np.arange(100.0, 130.0)}))
    chosen = {config.MODEL_PROPHET: 11.0, config.MODEL_ARIMA: 22.0, config.MODEL_SEASONAL_NAIVE: 33.0}
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = forecast.forecast_all_districts(pool, matrix, chosen)

    assert len(rows) == 2 * 3 * 60
    assert rows[["district_id", "model", "month"]].drop_duplicates().shape[0] == len(rows)
    assert rows.equals(rows.sort_values(["district_id", "model", "month"], ignore_index=True))
    assert {str(month) for month in rows["trained_until"]} == {"2005-07"}  # 30 months from 2003-02
    assert str(rows["month"].min()) == "2005-08"
    # Each district's forecast comes from its own history
    assert rows.loc[rows["district_id"] == 1, "yhat_mm"].unique().tolist() == [29.0]
    assert rows.loc[rows["district_id"] == 2, "yhat_mm"].unique().tolist() == [129.0]


@pytest.mark.usefixtures("stand_in_models")
def test_each_model_is_given_its_own_chosen_setting():
    """The stand-in writes the setting it received into the band columns, so a mix-up between models would show."""
    matrix = forecast.monthly_values(groundwater_table({1: np.arange(30.0)}))
    chosen = {config.MODEL_PROPHET: 11.0, config.MODEL_ARIMA: 22.0, config.MODEL_SEASONAL_NAIVE: 33.0}
    with ThreadPoolExecutor(max_workers=1) as pool:
        rows = forecast.forecast_all_districts(pool, matrix, chosen)
    assert rows.groupby("model")["lower_mm"].unique().apply(list).to_dict() == {
        config.MODEL_PROPHET: [11.0], config.MODEL_ARIMA: [22.0], config.MODEL_SEASONAL_NAIVE: [33.0]}

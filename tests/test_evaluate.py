# Tests the backtest: the models see only past months, and the saved results are the right ones.

import csv

import numpy as np
import pandas as pd
import pytest

from core import clean, config, evaluate, forecast

QUETTA = 28


@pytest.fixture(scope="module")
def matrix():
    return evaluate.input_matrix()


@pytest.fixture(scope="module")
def real_values():
    with open(config.COMBINED_CSV, encoding="utf-8", newline="") as csv_file:
        return {(int(row["district_id"]), row["month"]): float(row["gws_mm"]) for row in csv.DictReader(csv_file)}


def test_choosing_ends_before_reporting(saved_backtest):
    months = {group: {row["month"] for row in saved_backtest if row["group"] == group}
              for group in ("choosing", "reporting")}
    assert (max(months["choosing"]), min(months["reporting"])) == ("2017-05", "2017-06")


@pytest.mark.parametrize("group, date", [("TUNING_ORIGINS", "2013-05"), ("REPORTING_ORIGINS", config.LAST_MONTH)])
def test_overlapping_test_dates_are_refused(matrix, monkeypatch, group, date):
    evaluate.check_cutoffs(matrix.columns)
    monkeypatch.setattr(config, group, (*getattr(config, group), date))
    with pytest.raises(clean.DataValidationError, match="earlier test dates"):
        evaluate.check_cutoffs(matrix.columns)


def test_models_see_only_past_months(matrix, monkeypatch):
    seen = []

    def spy(history, horizon, setting):
        seen.append(str(history.index[-1]))
        return forecast.seasonal_naive_forecast(history, horizon)

    for model in config.FORECAST_MODELS:
        monkeypatch.setitem(forecast.FORECASTERS, model, spy)
    dates = config.TUNING_ORIGINS + config.REPORTING_ORIGINS
    one_setting = {model: settings[:1] for model, settings in forecast.CANDIDATES.items()}
    evaluate.backtest_district(QUETTA, matrix.loc[QUETTA], dates, one_setting)
    assert seen == [date for date in dates for _ in range(3)]


# Every month after the test date is changed by 100 mm. The forecasts and their ranges must equal the saved ones.
def test_later_months_change_nothing(matrix):
    date = "2017-05"
    changed = matrix.loc[QUETTA].copy()
    changed[changed.index > pd.Period(date, "M")] += 100
    chosen = evaluate.chosen_settings(pd.DataFrame(clean.read_forecast_run()["tuning"]))
    rows = evaluate.backtest_district(QUETTA, changed, (date,), {model: (chosen[model],) for model in chosen})
    saved = pd.read_csv(config.BACKTEST_CSV).query("district_id == @QUETTA and origin == @date")
    both = rows.merge(saved, on=["model", "horizon_month"], suffixes=("", "_saved"))
    assert len(rows) == len(both) == 3 * 60
    for column in ("predicted_mm", "lower_mm", "upper_mm"):
        assert both[column].tolist() == pytest.approx(both[f"{column}_saved"].tolist(), abs=1e-6, nan_ok=True)
    assert both["actual_mm"].tolist() == pytest.approx((both["actual_mm_saved"] + 100).tolist())


def test_lowest_error_is_chosen():
    rows = pd.DataFrame({"model": "arima", "setting": ["a", "b", "c"], "district_id": 1, "clean_fit": True,
                         "predicted_mm": [3.0, -1.0, 2.0], "actual_mm": 0.0, "lower_mm": -1.0, "upper_mm": 1.0})
    table = evaluate.tuning_table(rows)
    assert table["mean_rmse_mm"].tolist() == [3, 1, 2]
    assert table["chosen"].tolist() == [False, True, False]


def test_new_inputs_need_new_fitting(matrix, monkeypatch):
    fingerprint = evaluate.input_fingerprint(matrix)
    assert evaluate.input_fingerprint(matrix + 0.001) != fingerprint
    monkeypatch.setattr(config, "FORECAST_RANDOM_SEED", 1)
    assert evaluate.input_fingerprint(matrix) != fingerprint


def test_same_inputs_skip_the_fitting(monkeypatch):
    monkeypatch.setattr(evaluate, "compute_results", lambda *_: pytest.fail("the saved results are out of date"))
    assert evaluate.run_forecasting() is False


def test_saved_real_values_are_right(saved_backtest, real_values):
    assert len(saved_backtest) == 35 * 3 * 9 * 60
    for row in saved_backtest:
        assert row["month"] == str(pd.Period(row["origin"], "M") + row["ahead"])
        assert row["actual"] == real_values[row["district"], row["month"]]


def test_saved_naive_repeats_last_year(saved_backtest, real_values):
    for row in saved_backtest:
        if row["model"] == "seasonal_naive":
            same_month_last_year = pd.Period(row["origin"], "M") - 11 + (row["ahead"] - 1) % 12
            assert row["predicted"] == real_values[row["district"], str(same_month_last_year)]


def test_saved_forecasts_are_complete(matrix):
    forecasts = pd.read_csv(config.FORECAST_CSV)
    next_months = pd.period_range(matrix.columns[-1] + 1, periods=60, freq="M").astype(str).tolist()
    for (_, model), rows in forecasts.groupby(["district_id", "model"]):
        assert rows["month"].tolist() == next_months
        if model == "seasonal_naive":
            assert rows[["lower_mm", "upper_mm"]].isna().all(axis=None)
        else:
            assert (rows["lower_mm"] < rows["yhat_mm"]).all() and (rows["yhat_mm"] < rows["upper_mm"]).all()
    lowest = forecasts["district_id"].map(matrix.min(axis=1))
    assert len(forecasts) == 35 * 3 * 60
    assert np.array_equal(forecasts["below_floor"], forecasts["yhat_mm"] < lowest)


@pytest.mark.parametrize("read, path", [(clean.build_forecast_rows, config.FORECAST_CSV),
                                        (clean.build_backtest_rows, config.BACKTEST_CSV),
                                        (clean.build_accuracy_rows, config.ACCURACY_CSV)])
def test_incomplete_results_are_refused(read, path, tmp_path):
    pd.read_csv(path).iloc[1:].to_csv(tmp_path / path.name, index=False)
    with pytest.raises(clean.DataValidationError, match="rows instead of"):
        read(tmp_path / path.name)

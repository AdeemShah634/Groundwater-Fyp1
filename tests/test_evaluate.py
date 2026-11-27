"""Tests for core/evaluate.py. No database is needed here.

The plumbing is tested with instant stand-in models whose errors are known exactly, so every expected
number can be worked out by hand. The saved results are then checked against the real data with plain Python.
"""

import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import pytest

from core import clean, config, evaluate, forecast

MONTHS = pd.period_range(config.FIRST_MONTH, config.LAST_MONTH, freq="M")
# The first and last forecast month: the month after the data end, and 60 months on
FORECAST_SPAN = [str(MONTHS[-1] + 1), str(MONTHS[-1] + config.FORECAST_HORIZON_MONTHS)]
PROPHET, ARIMA, NAIVE = config.MODEL_PROPHET, config.MODEL_ARIMA, config.MODEL_SEASONAL_NAIVE
AVERAGE_YEAR = config.MODEL_AVERAGE_YEAR
# How far each stand-in candidate's forecast is from the truth, in mm. The smallest of each model must be chosen.
MISS = {
    PROPHET: dict(zip(config.PROPHET_CHANGEPOINT_PRIOR_SCALES, (4.0, 1.0, 2.0, 8.0))),
    ARIMA: dict(zip(config.ARIMA_CANDIDATES, (3.0, 0.5, 2.0, 6.0))),
    NAIVE: {None: 0.0},
    AVERAGE_YEAR: {None: 2.0},
}
STAND_IN_BAND_MM = 3.0  # Wider than every chosen miss, so every chosen band holds the real value


def made_up_matrix(districts=35, level=500.0):
    """Return district values that never change, so a forecast's miss is exactly the stand-in's miss."""
    values = np.full((districts, len(MONTHS)), level) + np.arange(districts)[:, None]
    return pd.DataFrame(values, index=pd.RangeIndex(1, districts + 1, name="district_id"), columns=MONTHS)


def stand_in(model):
    """Return an instant stand-in for a model: the last value plus a miss that depends only on the setting, with a
    band of STAND_IN_BAND_MM on each side."""
    def stand_in_forecast(history, horizon, setting):
        yhat = np.full(horizon, history.iloc[-1] + MISS[model][setting])
        return forecast.forecast_table(yhat, lower=yhat - STAND_IN_BAND_MM, upper=yhat + STAND_IN_BAND_MM)
    return stand_in_forecast


def use_stand_ins(patch):
    """Replace every model with its instant stand-in."""
    for model in config.FORECAST_MODELS:
        patch.setitem(forecast.FORECASTERS, model, stand_in(model))


@pytest.fixture
def stand_in_models(monkeypatch):
    """Replace the real models with the instant stand-ins."""
    use_stand_ins(monkeypatch)


@pytest.fixture(scope="module")
def results():
    """Run the whole calculation once on made-up data with stand-in models.

    Returns (backtest, accuracy, forecasts, tuning table).
    """
    with pytest.MonkeyPatch.context() as patch:
        use_stand_ins(patch)
        with ThreadPoolExecutor(max_workers=2) as pool:
            return evaluate.compute_results(pool, made_up_matrix())


def backtest_rows(predicted, actual, lower=None, upper=None, model=PROPHET):
    """Make backtest rows by hand, for checking the error sums."""
    return pd.DataFrame({"model": model, "predicted_mm": predicted, "actual_mm": actual,
                         "lower_mm": np.nan if lower is None else lower,
                         "upper_mm": np.nan if upper is None else upper})


def as_table(matrix):
    """Take district values; return them as a groundwater table like the one clean.split_combined returns."""
    table = matrix.rename_axis(columns="month").stack().rename("gws_mm").reset_index()
    table["month"] = [month.to_timestamp().date() for month in table["month"]]
    in_gap = table["month"].map(lambda month: config.GRACE_GAP_FIRST_MONTH <= f"{month:%Y-%m}"
                                <= config.GRACE_GAP_LAST_MONTH)
    return table.assign(grace_gap=in_gap.astype(int))


# --- Cut-off points: the no-leakage rule ---

def test_every_tuning_forecast_ends_before_the_first_reporting_forecast_begins():
    last_tuning_month = max(evaluate.to_periods(config.TUNING_ORIGINS)) + config.FORECAST_HORIZON_MONTHS
    first_reporting_month = min(evaluate.to_periods(config.REPORTING_ORIGINS)) + 1
    assert str(last_tuning_month) == "2017-05"
    assert str(first_reporting_month) == "2017-06"
    assert last_tuning_month < first_reporting_month


def test_the_real_cutoffs_pass_the_check():
    evaluate.check_cutoffs(MONTHS)


def test_a_tuning_cutoff_whose_forecast_would_overlap_the_reported_months_stops_the_run(monkeypatch):
    monkeypatch.setattr(config, "TUNING_ORIGINS", (*config.TUNING_ORIGINS, "2013-05"))
    with pytest.raises(clean.DataValidationError, match="a tuning forecast runs to 2018-05, past the first reporting"):
        evaluate.check_cutoffs(MONTHS)


def test_a_reporting_cutoff_with_too_few_real_months_after_it_stops_the_run(monkeypatch):
    monkeypatch.setattr(config, "REPORTING_ORIGINS", (*config.REPORTING_ORIGINS, "2022-05"))
    with pytest.raises(clean.DataValidationError, match=f"past the newest month {config.LAST_MONTH}"):
        evaluate.check_cutoffs(MONTHS)


def test_a_model_is_only_ever_given_the_months_up_to_its_cutoff(monkeypatch):
    seen = []

    def spy(history, horizon, setting):
        seen.append((str(history.index[0]), str(history.index[-1]), len(history)))
        return stand_in(NAIVE)(history, horizon, setting)

    monkeypatch.setitem(forecast.FORECASTERS, NAIVE, spy)
    values = made_up_matrix(1).loc[1]
    evaluate.backtest_district(1, values, ("2009-05", "2021-05"), {NAIVE: (None,)})
    assert seen == [("2003-02", "2009-05", 76), ("2003-02", "2021-05", 220)]


def test_changing_the_months_after_a_cutoff_cannot_change_the_forecast_made_from_it():
    """The real seasonal-naive model is used. Only the real values it is compared with may differ."""
    values = pd.Series(np.arange(len(MONTHS), dtype=float), index=MONTHS)
    changed = values.copy()
    changed.loc["2017-06":] += 1000
    first = evaluate.backtest_district(1, values, ("2017-05",), {NAIVE: (None,)})
    second = evaluate.backtest_district(1, changed, ("2017-05",), {NAIVE: (None,)})
    assert first["predicted_mm"].equals(second["predicted_mm"])
    assert (second["actual_mm"] - first["actual_mm"] == 1000).all()


def test_each_forecast_is_put_beside_the_real_value_of_the_same_month():
    values = pd.Series(np.arange(len(MONTHS), dtype=float), index=MONTHS)
    rows = evaluate.backtest_district(7, values, ("2017-05",), {NAIVE: (None,)})
    assert len(rows) == 60 and (rows["district_id"] == 7).all()
    assert [str(month) for month in rows["month"].iloc[[0, -1]]] == ["2017-06", "2022-05"]
    assert rows["horizon_month"].tolist() == list(range(1, 61))
    assert rows["actual_mm"].tolist() == [values[month] for month in rows["month"]]
    # Seasonal-naive repeats the last 12 real values, which here are 160 to 171
    assert rows["predicted_mm"].tolist() == [160.0 + position % 12 for position in range(60)]


# --- Error sums, by hand ---

def test_rmse_and_mae_by_hand():
    """Misses of 3, -4 and 0 mm: MAE = 7/3, RMSE = sqrt(25/3)."""
    summary = evaluate.error_summary(backtest_rows([13.0, 6.0, 5.0], [10.0, 10.0, 5.0]), ["model"]).iloc[0]
    assert summary["mae_mm"] == pytest.approx(7 / 3)
    assert summary["rmse_mm"] == pytest.approx(math.sqrt(25 / 3))
    assert summary["rmse_mm"] > summary["mae_mm"]


def test_coverage_counts_real_values_inside_the_band_including_its_edges():
    rows = backtest_rows(predicted=[10.0] * 4, actual=[8.0, 9.0, 12.0, 12.5], lower=[9.0] * 4, upper=[12.0] * 4)
    assert evaluate.error_summary(rows, ["model"])["coverage_pct"].iloc[0] == 50.0  # 9 and 12 are inside


def test_a_model_without_a_band_has_empty_coverage_not_zero():
    summary = evaluate.error_summary(backtest_rows([1.0, 2.0], [1.0, 2.0], model=NAIVE), ["model"])
    assert pd.isna(summary["coverage_pct"].iloc[0])


def test_horizon_years_are_twelve_months_each():
    assert evaluate.horizon_year(pd.Series([1, 12, 13, 24, 49, 60])).tolist() == [1, 1, 2, 2, 5, 5]


# --- Choosing the settings ---

def test_the_candidate_with_the_lowest_score_is_chosen_for_each_model(results):
    table = results[3].set_index("setting")
    assert table.loc[table["chosen"], "model"].tolist() == [PROPHET, ARIMA, NAIVE, AVERAGE_YEAR]
    assert table.index[table["chosen"]].tolist() == ["changepoint_prior_scale=0.01", "(1,0,0)(0,1,1,12)", "none",
                                                     "none"]
    # The values never change, so each candidate's score is exactly its stand-in's miss
    assert table["mean_rmse_mm"].tolist() == pytest.approx(
        [miss for misses in MISS.values() for miss in misses.values()])


def test_chosen_settings_are_given_back_in_the_form_the_models_take(results):
    assert evaluate.chosen_settings(results[3]) == {
        PROPHET: 0.01, ARIMA: config.ARIMA_CANDIDATES[1], NAIVE: None, AVERAGE_YEAR: None}


def test_equal_scores_choose_the_first_candidate_only():
    rows = pd.concat([backtest_rows([1.0] * 60, [0.0] * 60).assign(setting=setting, district_id=1, clean_fit=True)
                      for setting in ("first", "second")])
    assert evaluate.tuning_table(rows)["chosen"].tolist() == [True, False]


@pytest.mark.usefixtures("stand_in_models")
def test_the_months_used_for_reporting_cannot_change_the_choice():
    """Everything after the last tuning forecast is replaced by wild values; the scores do not move."""
    calm = made_up_matrix(3)
    wild = calm.copy()
    wild.loc[:, "2017-06":] = 9999.0
    with ThreadPoolExecutor(max_workers=2) as pool:
        tables = [evaluate.tuning_table(forecast.map_districts(
            pool, evaluate.backtest_district, matrix, config.TUNING_ORIGINS, forecast.CANDIDATES, label="Test"))
            for matrix in (calm, wild)]
    pd.testing.assert_frame_equal(tables[0], tables[1])


def test_marked_fits_are_counted_once_per_fit_not_once_per_row():
    rows = pd.DataFrame({"model": [ARIMA] * 120 + [PROPHET] * 60, "clean_fit": [False] * 60 + [True] * 120})
    assert evaluate.marked_fits(rows, ["model"]).to_dict() == {ARIMA: 1, PROPHET: 0}


# --- The whole calculation ---

def test_the_backtest_keeps_only_the_chosen_settings_for_all_nine_cutoffs(results):
    backtest = results[0]
    assert len(backtest) == 35 * 4 * 9 * 60
    assert backtest[["district_id", "model", "origin", "month"]].drop_duplicates().shape[0] == len(backtest)
    assert sorted({str(origin) for origin in backtest["origin"]}) == sorted(
        config.TUNING_ORIGINS + config.REPORTING_ORIGINS)
    assert backtest.groupby("model")["setting"].unique().apply(list).to_dict() == {
        ARIMA: ["(1,0,0)(0,1,1,12)"], PROPHET: ["changepoint_prior_scale=0.01"], NAIVE: ["none"],
        AVERAGE_YEAR: ["none"]}


def test_accuracy_has_one_row_per_district_model_year_and_kind_of_cutoff(results):
    accuracy = results[1]
    assert list(accuracy.columns) == clean.ACCURACY_COLUMNS
    assert len(accuracy) == 35 * 4 * 5 * 2
    assert accuracy.groupby(["district_id", "model", "horizon_year"])["used_for_tuning"].sum().eq(1).all()
    # Each chosen stand-in misses by a fixed amount inside its 3 mm band
    chosen_miss = {ARIMA: [0.5], PROPHET: [1.0], NAIVE: [0.0], AVERAGE_YEAR: [2.0]}
    by_model = accuracy.groupby("model")
    assert by_model["rmse_mm"].unique().apply(list).to_dict() == chosen_miss
    assert by_model["mae_mm"].unique().apply(list).to_dict() == chosen_miss
    assert (accuracy["coverage_pct"] == 100.0).all()


def test_rows_from_tuning_cutoffs_are_the_ones_marked_as_used_for_tuning(results):
    backtest = results[0]
    marked = evaluate.from_tuning_cutoff(backtest)
    assert {str(origin) for origin in backtest.loc[marked, "origin"]} == set(config.TUNING_ORIGINS)
    assert {str(origin) for origin in backtest.loc[~marked, "origin"]} == set(config.REPORTING_ORIGINS)
    assert max(backtest.loc[marked, "month"]) < min(backtest.loc[~marked, "month"])


def test_final_forecasts_use_the_chosen_settings_and_the_whole_record(results):
    forecasts = results[2]
    assert len(forecasts) == 35 * 4 * 60
    assert {str(month) for month in forecasts["trained_until"]} == {config.LAST_MONTH}
    assert [str(forecasts["month"].min()), str(forecasts["month"].max())] == FORECAST_SPAN
    first_district = forecasts[forecasts["district_id"] == 1].groupby("model")["yhat_mm"].unique().apply(list)
    assert first_district.to_dict() == {ARIMA: [500.5], PROPHET: [501.0], NAIVE: [500.0], AVERAGE_YEAR: [502.0]}
    # A forecast equal to the lowest real value (seasonal-naive here) is not under it
    assert not forecasts["below_floor"].any()


# --- Saving, reading back and skipping ---

@pytest.fixture
def saved(results, tmp_path):
    """Save the stand-in results into a temporary folder; return the paths."""
    paths = {name: tmp_path / name for name in ("backtest.csv", "accuracy.csv", "forecasts.csv", "run.json")}
    evaluate.save_results(*results, "made-up-fingerprint", *paths.values())
    return paths


def test_saved_files_read_back_as_the_rows_the_database_expects(saved):
    backtest = clean.build_backtest_rows(saved["backtest.csv"])
    accuracy = clean.build_accuracy_rows(saved["accuracy.csv"])
    forecasts = clean.build_forecast_rows(saved["forecasts.csv"], saved["run.json"])
    assert (list(backtest.columns), len(backtest)) == (clean.BACKTEST_COLUMNS, 75_600)
    assert (list(accuracy.columns), len(accuracy)) == (clean.ACCURACY_COLUMNS, 1_400)
    assert (list(forecasts.columns), len(forecasts)) == (clean.FORECAST_COLUMNS, 8_400)
    assert {month.day for month in backtest["month"]} == {1}
    assert forecasts["run_at"].nunique() == 1 and str(forecasts["run_at"].dt.tz) == "UTC"


def test_the_run_record_names_the_chosen_settings_and_the_marked_fits(saved):
    run = json.loads(saved["run.json"].read_text(encoding="utf-8"))
    assert run["fingerprint"] == "made-up-fingerprint"
    assert run["chosen"] == {PROPHET: "changepoint_prior_scale=0.01", ARIMA: "(1,0,0)(0,1,1,12)", NAIVE: "none",
                             AVERAGE_YEAR: "none"}
    assert run["marked_fits"] == {model: 0 for model in config.FORECAST_MODELS}
    assert len(run["tuning"]) == 10  # 4 settings each for Prophet and ARIMA, 1 for each yardstick


@pytest.mark.parametrize("name, problem", [("backtest.csv", "Backtest file: 75599 rows, expected 75600"),
                                           ("accuracy.csv", "Accuracy file: 1399 rows, expected 1400")])
def test_a_result_file_with_a_row_missing_is_refused(saved, name, problem):
    pd.read_csv(saved[name]).iloc[:-1].to_csv(saved[name], index=False)
    reader = clean.build_backtest_rows if name == "backtest.csv" else clean.build_accuracy_rows
    with pytest.raises(clean.DataValidationError, match=problem):
        reader(saved[name])


def test_a_missing_result_file_names_the_command_that_creates_it(tmp_path):
    with pytest.raises(clean.DataValidationError, match="python -m core.evaluate"):
        clean.build_backtest_rows(tmp_path / "no_such_file.csv")


def test_the_fingerprint_changes_with_the_data_and_a_setting(monkeypatch):
    matrix = made_up_matrix(2)
    fingerprint = evaluate.input_fingerprint(matrix)
    assert evaluate.input_fingerprint(made_up_matrix(2)) == fingerprint
    changed = matrix.copy()
    changed.iloc[0, 0] += 0.001
    assert evaluate.input_fingerprint(changed) != fingerprint
    monkeypatch.setattr(config, "FORECAST_RANDOM_SEED", config.FORECAST_RANDOM_SEED + 1)
    assert evaluate.input_fingerprint(matrix) != fingerprint


def test_results_count_as_current_only_if_every_file_exists_and_the_fingerprint_matches(saved):
    files = (saved["backtest.csv"], saved["accuracy.csv"], saved["forecasts.csv"])
    assert evaluate.results_are_current("made-up-fingerprint", saved["run.json"], files)
    assert not evaluate.results_are_current("another-fingerprint", saved["run.json"], files)
    saved["accuracy.csv"].unlink()
    assert not evaluate.results_are_current("made-up-fingerprint", saved["run.json"], files)


def test_unchanged_inputs_skip_the_fitting_but_still_write_the_report(saved, tmp_path, monkeypatch):
    matrix = made_up_matrix()
    combined = tmp_path / "combined.csv"
    as_table(matrix).assign(month=lambda table: table["month"].map("{:%Y-%m}".format), rain_mm=0.0,
                            gws_flag="ok", rain_flag="ok").to_csv(combined, index=False)
    run = json.loads(saved["run.json"].read_text(encoding="utf-8"))
    run["fingerprint"] = evaluate.input_fingerprint(evaluate.input_matrix(combined))
    saved["run.json"].write_text(json.dumps(run), encoding="utf-8")

    def must_not_run(*_inputs):
        raise AssertionError("the models were fitted although nothing had changed")

    monkeypatch.setattr(evaluate, "compute_results", must_not_run)
    ran = evaluate.run_forecasting(combined, saved["backtest.csv"], saved["accuracy.csv"], saved["forecasts.csv"],
                                   saved["run.json"], tmp_path / "report.md", tmp_path / "figures")
    assert ran is False
    assert (tmp_path / "report.md").read_text(encoding="utf-8").startswith("# Part 05")
    assert sorted(path.name for path in (tmp_path / "figures").iterdir()) == sorted(
        [evaluate.ERROR_CHART, evaluate.COVERAGE_CHART, evaluate.EXAMPLE_CHART])


# --- What the report says ---

def test_the_model_shown_is_arima():
    """Every test below that names the model shown rests on this one decision in core/config.py (BUILD_PLAN_V3 step
    S2: the Part 5 rule between ARIMA and Prophet)."""
    assert config.MODEL_SHOWN == config.MODEL_ARIMA
    # The model shown comes first in every report table
    assert evaluate.MODELS == [ARIMA, PROPHET, NAIVE, AVERAGE_YEAR]
    assert config.MODEL_SHOWN in config.MODELS_WITH_BAND


def test_the_report_says_plainly_when_the_model_shown_is_not_the_most_accurate(saved):
    """With the stand-ins, seasonal-naive never misses, so it must be named as the most accurate."""
    report = evaluate.build_report(
        clean.build_backtest_rows(saved["backtest.csv"]), clean.build_accuracy_rows(saved["accuracy.csv"]),
        clean.build_forecast_rows(saved["forecasts.csv"], saved["run.json"]),
        clean.read_forecast_run(saved["run.json"]), as_table(made_up_matrix()))
    assert ("ARIMA, the model shown, is not the most accurate model in this test. Seasonal-naive has the lowest error "
            "in 35 of 35 districts, against 0 for ARIMA.") in report
    assert "ARIMA in 0, Prophet in 0, Seasonal-naive in 35, Normal year in 0 of 35 districts" in report
    assert "| Year 5 | 0.5 | 1.0 | 0.0 | 2.0 | 0.5 | 1.0 | 0.0 | 2.0 |" in report
    assert "- **What was tested:** 4 models on 35 districts." in report
    assert "The two yardsticks are never candidates. Other models tried, and why they were removed" in report
    assert "- **Model shown:** ARIMA, chosen by the Part 5 rule: of ARIMA and Prophet" in report
    assert "the model with the lowest error in the most districts is Seasonal-naive (35 of 35), not ARIMA (0)" in report
    assert "**No lower limit for `GWS_tavg` is stated**" in report
    assert "**No forecast was capped or changed.**" in report
    assert "stored water in mm, not depth to the water table" in report
    assert "not a single-well measurement" in report


def errors_table(prophet, arima, naive):
    """Make a whole-horizon error table by hand: one row per district, one column per model."""
    return pd.DataFrame({PROPHET: prophet, ARIMA: arima, NAIVE: naive})


def test_the_verdict_follows_the_numbers_however_the_model_shown_did(monkeypatch):
    monkeypatch.setattr(config, "MODEL_SHOWN", ARIMA)  # The sentences are about whichever model is shown
    shown_best = evaluate.accuracy_verdict(errors_table([2.0, 2.0, 1.0], [1.0, 1.0, 4.0], [3.0, 3.0, 6.0]))
    assert shown_best == ("ARIMA, the model shown, has the lowest error in 2 of 3 districts, more than any other "
                          "model.")

    shown_beaten = evaluate.accuracy_verdict(errors_table([1.0, 1.0, 5.0], [2.0, 2.0, 4.0], [3.0, 3.0, 6.0]))
    assert shown_beaten.startswith("ARIMA, the model shown, is not the most accurate model in this test. Prophet "
                                   "has the lowest error in 2 of 3 districts, against 1 for ARIMA.")
    assert "repeating last year" not in shown_beaten

    worse_than_naive = evaluate.accuracy_verdict(errors_table([1.0, 1.0, 1.0], [5.0, 5.0, 5.0], [3.0, 3.0, 3.0]))
    assert "ARIMA's error (5.0 mm) is larger than that of simply repeating last year (3.0 mm)" in worse_than_naive

    level = evaluate.accuracy_verdict(errors_table([1.0, 5.0], [5.0, 1.0], [9.0, 9.0]))
    assert level.startswith("ARIMA, the model shown, and Prophet each have the lowest error in 1 of 2 districts")


def test_the_choosing_cutoffs_are_reported_whether_or_not_they_back_the_model_shown(monkeypatch):
    monkeypatch.setattr(config, "MODEL_SHOWN", ARIMA)  # The sentences are about whichever model is shown
    backs_it = evaluate.choice_check(errors_table([2.0, 2.0, 2.0], [1.0, 1.0, 3.0], [3.0, 3.0, 1.0]))
    assert backs_it.startswith("On the choosing cut-offs ARIMA also has the lowest error in the most districts "
                               "(2 of 3)")
    does_not = evaluate.choice_check(errors_table([1.0, 1.0, 3.0], [2.0, 2.0, 1.0], [3.0, 3.0, 3.0]))
    assert "is Prophet (2 of 3), not ARIMA (1)" in does_not
    assert "rests on the reporting cut-offs only" in does_not


def test_the_band_verdict_covers_all_three_cases():
    years = [1, 2, 3, 4, 5]
    # A year 1.2 points short of the promise (78.8%) is within the 5-point slack: not called too narrow
    about_right = evaluate.coverage_verdict(pd.Series([88.6, 82.1, 82.2, 78.8, 80.3], years), "ARIMA")
    assert about_right.startswith("ARIMA's band held the real value 79% to 89% of the time, against the 80% it "
                                  "promises. No year falls more than 5 points short")
    assert "it is not too narrow" in about_right
    always_short = evaluate.coverage_verdict(pd.Series([74.9, 70, 60, 50, 40], years), "ARIMA")
    assert "It falls more than 5 points short in every year." in always_short
    assert "the band is too narrow: ARIMA is more confident than its record justifies" in always_short
    # Exactly 5 points short (75%) is still inside the slack; 74% is not
    mixed = evaluate.coverage_verdict(pd.Series([85.0, 75, 74, 70, 69], years), "Prophet")
    assert "It falls more than 5 points short in years 3, 4 and 5." in mixed
    assert "too narrow: Prophet is more confident" in mixed


def test_the_report_says_so_when_the_band_does_not_widen_as_fast_as_the_error_grows():
    years = [1, 5]
    slow_band = evaluate.uncertainty_text(pd.Series([5.0, 15.0], years), pd.Series([25.0, 26.0], years), "ARIMA")
    assert "ARIMA's typical error in year 5 is 3.0 times its error in year 1" in slow_band
    assert "widens less than that" in slow_band
    keeping_pace = evaluate.uncertainty_text(pd.Series([5.0, 15.0], years), pd.Series([10.0, 40.0], years), "ARIMA")
    assert "widens with it" in keeping_pace


def test_a_forecast_any_amount_under_the_lowest_real_value_is_below_the_floor():
    lowest = pd.Series({1: 492.0, 2: 300.0})
    rows = pd.DataFrame({"district_id": [1, 1, 1, 2], "yhat_mm": [492.0, 491.999, 492.001, 491.0]})
    assert evaluate.below_floor(rows, "yhat_mm", lowest).tolist() == [False, True, False, False]


def test_a_forecast_under_the_floor_is_flagged_and_left_exactly_as_the_model_gave_it(monkeypatch):
    """ARIMA's stand-in forecasts 5 mm under the last value, which is also the lowest: flagged, not capped."""
    def five_under(history, horizon, setting):
        return forecast.forecast_table(np.full(horizon, history.iloc[-1] - 5.0))

    use_stand_ins(monkeypatch)
    monkeypatch.setitem(forecast.FORECASTERS, ARIMA, five_under)
    with ThreadPoolExecutor(max_workers=2) as pool:
        forecasts = evaluate.compute_results(pool, made_up_matrix(2))[2]
    flagged = forecasts.groupby("model")["below_floor"].mean().to_dict()
    assert flagged == {model: float(model == ARIMA) for model in config.FORECAST_MODELS}
    assert forecasts.loc[forecasts["model"] == ARIMA, "yhat_mm"].unique().tolist() == [495.0, 496.0]


# --- The saved results, checked against the real data with plain Python ---

def read_csv_rows(path):
    """Read a CSV with Python's csv reader on purpose: it shares no code with the path that wrote the file."""
    with open(path, encoding="utf-8", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def real_values():
    """Return {(district_id, 'YYYY-MM'): groundwater value} from the combined file."""
    return {(int(row["district_id"]), row["month"]): float(row["gws_mm"])
            for row in read_csv_rows(config.COMBINED_CSV)}


def test_saved_results_were_made_from_the_current_data_settings_and_code():
    """If this fails, the forecasting code or the data changed after the results were made: rerun core.evaluate."""
    groundwater, _ = clean.split_combined()
    assert clean.read_forecast_run()["fingerprint"] == evaluate.input_fingerprint(evaluate.input_matrix())


def test_saved_actual_values_are_the_real_values_of_those_months():
    truth = real_values()
    rows = read_csv_rows(config.BACKTEST_CSV)
    assert len(rows) == 75_600  # 35 districts x 4 models x 9 cut-offs x 60 months
    assert all(float(row["actual_mm"]) == truth[int(row["district_id"]), row["month"]] for row in rows)


def test_saved_seasonal_naive_forecasts_repeat_the_last_year_before_each_cutoff():
    """Worked out again from the combined file. It also proves that no month after a cut-off was used."""
    truth = real_values()
    for row in read_csv_rows(config.BACKTEST_CSV):
        if row["model"] == NAIVE:
            origin = pd.Period(row["origin"], freq="M")
            source_month = origin - 11 + (int(row["horizon_month"]) - 1) % 12
            assert float(row["predicted_mm"]) == truth[int(row["district_id"]), str(source_month)]


def test_saved_strict_split_no_month_is_in_both_groups():
    rows = read_csv_rows(config.BACKTEST_CSV)
    tuning_months = {row["month"] for row in rows if row["origin"] in config.TUNING_ORIGINS}
    reporting_months = {row["month"] for row in rows if row["origin"] in config.REPORTING_ORIGINS}
    assert tuning_months and reporting_months and not tuning_months & reporting_months
    assert max(tuning_months) == "2017-05" and min(reporting_months) == "2017-06"


@pytest.mark.parametrize("model", config.FORECAST_MODELS)
def test_saved_accuracy_matches_a_calculation_by_hand(model):
    """Quetta, horizon year 3, reporting cut-offs: RMSE, MAE and coverage from the backtest file with plain Python."""
    quetta = str(clean.district_ids()["Quetta"])
    rows = [row for row in read_csv_rows(config.BACKTEST_CSV)
            if row["district_id"] == quetta and row["model"] == model and row["origin"] in config.REPORTING_ORIGINS
            and 25 <= int(row["horizon_month"]) <= 36]
    misses = [float(row["predicted_mm"]) - float(row["actual_mm"]) for row in rows]
    assert len(misses) == 5 * 12
    saved_row = next(row for row in read_csv_rows(config.ACCURACY_CSV)
                     if row["district_id"] == quetta and row["model"] == model and row["horizon_year"] == "3"
                     and row["used_for_tuning"] == "False")
    assert float(saved_row["rmse_mm"]) == pytest.approx(math.sqrt(sum(miss ** 2 for miss in misses) / len(misses)))
    assert float(saved_row["mae_mm"]) == pytest.approx(sum(abs(miss) for miss in misses) / len(misses))
    if model in config.MODELS_WITH_BAND:
        inside = sum(float(row["lower_mm"]) <= float(row["actual_mm"]) <= float(row["upper_mm"]) for row in rows)
        assert float(saved_row["coverage_pct"]) == pytest.approx(100 * inside / len(rows))
    else:
        assert saved_row["coverage_pct"] == ""


def test_saved_accuracy_file_is_what_the_saved_backtest_gives():
    recalculated = evaluate.accuracy_rows(clean.build_backtest_rows())
    pd.testing.assert_frame_equal(recalculated, clean.build_accuracy_rows(), rtol=1e-12)


def test_saved_settings_are_among_the_candidates_fixed_beforehand():
    run = clean.read_forecast_run()
    for model, settings in forecast.CANDIDATES.items():
        assert run["chosen"][model] in [forecast.setting_label(model, setting) for setting in settings]


def test_on_the_real_data_the_months_after_a_cutoff_cannot_change_a_forecast_made_from_it():
    """Step A6's leakage audit, kept as a test: every model with its saved setting, on one real district.

    The months after the first reporting cut-off are raised by 100 mm. The forecasts made from that cut-off must not
    move, and must be the ones in the saved backtest file.
    """
    matrix = evaluate.input_matrix()
    district_id = clean.district_ids()[config.EXAMPLE_DISTRICT]
    values = matrix.loc[district_id]
    origin = config.REPORTING_ORIGINS[0]
    falsified = values.copy()
    falsified[values.index > pd.Period(origin, freq="M")] += 100.0
    chosen = evaluate.chosen_settings(pd.DataFrame(clean.read_forecast_run()["tuning"]))
    candidates = {model: (setting,) for model, setting in chosen.items()}
    columns = ["predicted_mm", "lower_mm", "upper_mm"]
    real, changed = (evaluate.backtest_district(district_id, series, (origin,), candidates).sort_values(
        ["model", "horizon_month"], ignore_index=True) for series in (values, falsified))
    pd.testing.assert_frame_equal(real[columns], changed[columns])
    assert np.allclose(changed["actual_mm"] - real["actual_mm"], 100.0)  # The falsified months were the real ones
    saved = clean.build_backtest_rows()
    saved = saved[(saved["district_id"] == district_id) & (saved["origin"].astype(str).str[:7] == origin)
                  & saved["model"].isin(chosen)].sort_values(["model", "horizon_month"], ignore_index=True)
    assert saved["model"].tolist() == real["model"].tolist()
    np.testing.assert_allclose(saved[columns].to_numpy(), real[columns].to_numpy(), rtol=0, atol=1e-6)


def test_saved_forecasts_start_the_month_after_the_data_ends_and_run_sixty_months():
    forecasts = clean.build_forecast_rows()
    assert {f"{month:%Y-%m}" for month in forecasts["trained_until"]} == {config.LAST_MONTH}
    assert [f"{forecasts['month'].min():%Y-%m}", f"{forecasts['month'].max():%Y-%m}"] == FORECAST_SPAN
    assert forecasts.groupby(["district_id", "model"])["horizon_month"].apply(list).map(
        lambda months: months == list(range(1, 61))).all()
    banded = forecasts[forecasts["model"].isin(config.MODELS_WITH_BAND)]
    assert (banded["lower_mm"] <= banded["upper_mm"]).all()
    # A band built around its forecast surrounds it. The normal year's band is two percentiles of a lopsided spread,
    # which its average may leave.
    built_around = forecasts[forecasts["model"].isin([ARIMA, PROPHET])]
    assert (built_around["lower_mm"] < built_around["yhat_mm"]).all()
    assert (built_around["yhat_mm"] < built_around["upper_mm"]).all()
    assert forecasts.loc[forecasts["model"] == NAIVE, ["lower_mm", "upper_mm"]].isna().all(axis=None)


def test_saved_below_floor_flags_match_a_comparison_by_hand_and_no_forecast_is_capped():
    """The lowest real value of each district is worked out again from the combined file with plain Python."""
    lowest = {}
    for (district_id, _), value in real_values().items():
        lowest[district_id] = min(value, lowest.get(district_id, value))
    rows = read_csv_rows(config.FORECAST_CSV)
    assert all((row["below_floor"] == "True") == (float(row["yhat_mm"]) < lowest[int(row["district_id"])])
               for row in rows)
    # A capped forecast could never be under the floor, so one flagged row is enough to prove none was capped
    assert any(row["below_floor"] == "True" for row in rows)
    shown_flagged = [row for row in rows if row["below_floor"] == "True" and row["model"] == config.MODEL_SHOWN]
    assert all(float(row["yhat_mm"]) < lowest[int(row["district_id"])] for row in shown_flagged)


def test_the_saved_report_is_exactly_what_the_saved_results_produce():
    groundwater, _ = clean.split_combined()
    report = evaluate.build_report(clean.build_backtest_rows(), clean.build_accuracy_rows(),
                                   clean.build_forecast_rows(), clean.read_forecast_run(), groundwater)
    assert config.ACCURACY_REPORT.read_text(encoding="utf-8") == report

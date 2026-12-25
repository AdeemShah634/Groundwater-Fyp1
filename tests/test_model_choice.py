# Tests the accuracy figures and the H rule against a count by hand.

import csv
import math
import statistics
from collections import defaultdict

import pandas as pd
import pytest

from core import clean, config, evaluate, model_choice

DISTRICTS = range(1, 36)


# RMSE, MAE and the share of real values inside the 80% range, for each group of rows.
def scores_by_hand(rows, *keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[key] for key in keys)].append(row)
    scores = {}
    for key, found in groups.items():
        errors = [abs(row["predicted"] - row["actual"]) for row in found]
        rmse = math.sqrt(sum(error ** 2 for error in errors) / len(errors))
        has_range = found[0]["inside"] is not None
        inside = 100 * sum(row["inside"] for row in found) / len(found) if has_range else None
        scores[key] = {"rmse": rmse, "mae": sum(errors) / len(errors), "inside": inside}
    return scores


@pytest.fixture(scope="module")
def comparison():
    return model_choice.comparison(clean.build_backtest_rows(), clean.build_accuracy_rows())


def test_rmse_mae_and_range_by_hand():
    rows = pd.DataFrame({"model": "arima", "predicted_mm": [13.0, 6.0, 5.0, 8.0], "actual_mm": [10.0, 10.0, 5.0, 8.0],
                         "lower_mm": [11.0, 4.0, 5.0, 7.0], "upper_mm": [15.0, 8.0, 7.0, 9.0]})
    scores = evaluate.error_summary(rows, ["model"]).iloc[0]
    assert scores["rmse_mm"] == pytest.approx(math.sqrt((9 + 16 + 0 + 0) / 4))
    assert scores["mae_mm"] == pytest.approx((3 + 4 + 0 + 0) / 4)
    assert scores["coverage_pct"] == 50


def test_saved_accuracy_by_hand(saved_backtest):
    by_hand = scores_by_hand(saved_backtest, "district", "model", "year", "group")
    with open(config.ACCURACY_CSV, encoding="utf-8", newline="") as csv_file:
        saved = list(csv.DictReader(csv_file))
    assert len(saved) == len(by_hand) == 35 * 3 * 5 * 2
    for row in saved:
        group = "choosing" if row["used_for_tuning"] == "True" else "reporting"
        expected = by_hand[int(row["district_id"]), row["model"], int(row["horizon_year"]), group]
        assert float(row["rmse_mm"]) == pytest.approx(expected["rmse"])
        assert float(row["mae_mm"]) == pytest.approx(expected["mae"])
        inside = float(row["coverage_pct"]) if row["coverage_pct"] else None
        assert inside == pytest.approx(expected["inside"])


def test_scores_and_wins_by_hand(comparison, saved_backtest):
    by_hand = scores_by_hand(saved_backtest, "group", "model", "district")
    for group in comparison["groups"]:
        name = group["group"]
        for model in group["models"]:
            mine = [by_hand[name, model["model"], district] for district in DISTRICTS]
            lowest = [min(by_hand[name, other, district]["rmse"] for other in config.FORECAST_MODELS)
                      for district in DISTRICTS]
            assert model["score_mm"] == pytest.approx(statistics.mean(score["rmse"] for score in mine))
            assert model["mae_mm"] == pytest.approx(statistics.mean(score["mae"] for score in mine))
            assert model["district_wins"] == sum(score["rmse"] == best for score, best in zip(mine, lowest))
        assert sum(model["district_wins"] for model in group["models"]) == 35


def test_yearly_figures_by_hand(comparison, saved_backtest):
    reporting = [row for row in saved_backtest if row["group"] == "reporting"]
    by_district = scores_by_hand(reporting, "year", "model", "district")
    by_year = scores_by_hand(reporting, "year", "model")
    assert len(comparison["by_horizon_year"]) == 5 * 3
    for row in comparison["by_horizon_year"]:
        year, model = row["horizon_year"], row["model"]
        middle = statistics.median(by_district[year, model, district]["rmse"] for district in DISTRICTS)
        assert row["median_rmse_mm"] == pytest.approx(middle)
        assert row["coverage_pct"] == pytest.approx(by_year[year, model]["inside"])


# One step of three months for 20 districts, in both groups of test dates. Seasonal naive is always 2 mm off.
def made_up_backtest(wins, inside=60):
    rows = []
    for origin in ("2009-05-01", "2017-05-01"):
        for number in range(60):
            district, month = number // 3 + 1, number % 3 + 1
            error = 1.0 if district <= wins else 3.0
            lower, upper = (90.0, 110.0) if number < inside else (120.0, 130.0)
            rows.append([origin, district, month, "arima", 100 + error, lower, upper, 100.0])
            rows.append([origin, district, month, "seasonal_naive", 102.0, None, None, 100.0])
    return pd.DataFrame(rows, columns=["origin", "district_id", "horizon_month", "model", "predicted_mm", "lower_mm",
                                       "upper_mm", "actual_mm"])


@pytest.mark.parametrize("wins, passes", [(18, True), (17, False)])
def test_step_needs_18_districts(wins, passes):
    steps = model_choice.reliability_blocks(made_up_backtest(wins))
    assert steps["beats_yardstick"].tolist() == [wins, wins]
    assert steps["reliable"].tolist() == [passes, passes]


@pytest.mark.parametrize("inside, passes", [(42, True), (41, False)])
def test_step_needs_70_percent(inside, passes):
    steps = model_choice.reliability_blocks(made_up_backtest(20, inside))
    assert steps["coverage_pct"].tolist() == pytest.approx([inside / 60 * 100] * 2)
    assert steps["reliable"].tolist() == [passes, passes]


def test_tie_is_no_win():
    steps = model_choice.reliability_blocks(made_up_backtest(20).assign(predicted_mm=102.0))
    assert steps["beats_yardstick"].tolist() == [0, 0]


def test_both_groups_must_pass():
    good, bad = made_up_backtest(20), made_up_backtest(0)
    steps = model_choice.reliability_blocks(pd.concat([bad.iloc[:120], good.iloc[120:]]))
    assert steps["reliable"].tolist() == [False, True]
    assert model_choice.reliable_horizon(steps) == 0


def made_up_steps(*passes):
    return pd.DataFrame([{"group": group, "block": number, "reliable": passed}
                         for number, passed in enumerate(passes, start=1) for group in ("choosing", "reporting")])


@pytest.mark.parametrize("passes, months", [((False, True), 0), ((True, True, False, True), 6), ((True,) * 20, 60)])
def test_h_ends_at_first_failure(passes, months):
    assert model_choice.reliable_horizon(made_up_steps(*passes)) == months


def test_incomplete_backtest_is_refused():
    with pytest.raises(ValueError, match="incomplete"):
        model_choice.reliable_horizon(made_up_steps(True, True).iloc[1:])


def test_real_h_by_hand(comparison, saved_backtest):
    by_district = scores_by_hand(saved_backtest, "group", "step", "model", "district")
    by_step = scores_by_hand(saved_backtest, "group", "step", "model")
    steps = model_choice.reliability_blocks(clean.build_backtest_rows()).set_index(["group", "block"])
    passed = {}
    for group, step in steps.index:
        wins = sum(by_district[group, step, "arima", district]["rmse"]
                   < by_district[group, step, "seasonal_naive", district]["rmse"] for district in DISTRICTS)
        inside = by_step[group, step, "arima"]["inside"]
        passed[group, step] = wins >= 18 and inside >= 70
        assert steps.loc[(group, step), "beats_yardstick"] == wins
        assert steps.loc[(group, step), "coverage_pct"] == pytest.approx(inside)
    first_failure = min(step for (_, step), good in passed.items() if not good)
    assert len(passed) == 2 * 20
    assert comparison["reliable_horizon"]["horizon_months"] == 3 * (first_failure - 1) == 12

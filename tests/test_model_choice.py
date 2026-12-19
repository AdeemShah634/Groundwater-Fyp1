import csv
import json
from collections import defaultdict

import pandas as pd
import pytest

from core import clean, config, evaluate, model_choice

HORIZON_YEARS = range(1, config.FORECAST_HORIZON_MONTHS // config.MONTHS_PER_YEAR + 1)


@pytest.fixture(scope="module")
def rows():
    return clean.build_backtest_rows(config.BACKTEST_CSV), clean.build_accuracy_rows(config.ACCURACY_CSV)


@pytest.fixture(scope="module")
def result(rows):
    return model_choice.comparison(*rows)


def test_the_choosing_cut_offs_come_first_and_never_overlap_the_reporting_ones(result):
    choosing, reporting = result["groups"]
    assert (choosing["group"], choosing["used_for_tuning"]) == (model_choice.CHOOSING, True)
    assert (reporting["group"], reporting["used_for_tuning"]) == (model_choice.REPORTING, False)
    assert choosing["cutoffs"] == list(config.TUNING_ORIGINS)
    assert reporting["cutoffs"] == list(config.REPORTING_ORIGINS)
    assert choosing["last_forecast_month"] < reporting["first_forecast_month"]


def test_choosing_scores_are_the_scores_that_chose_each_setting(result):
    run = json.loads(config.FORECAST_RUN_FILE.read_text(encoding="utf-8"))
    chosen = {row["model"]: row["mean_rmse_mm"] for row in run["tuning"] if row["chosen"]}
    scores = {model["model"]: model["score_mm"] for model in result["groups"][0]["models"]}
    assert scores == pytest.approx(chosen, rel=1e-12)


def test_every_district_is_won_by_exactly_one_model(result):
    for group in result["groups"]:
        assert sum(model["district_wins"] for model in group["models"]) == group["districts"]
        assert group["districts"] == len(config.DISTRICT_NAMES)


def test_mae_is_worked_out_like_the_rmse_score_and_districts_are_still_won_on_rmse(rows, result):
    backtest = rows[0]
    for group, group_rows in zip(result["groups"], (backtest[evaluate.from_tuning_cutoff(backtest)],
                                                    evaluate.reported_rows(backtest))):
        mae = evaluate.district_errors(group_rows, "mae_mm").mean()
        by_district = pd.DataFrame(group["by_district"])
        assert len(by_district) == group["districts"] * len(model_choice.MODELS)
        means = by_district.groupby("model")[["rmse_mm", "mae_mm"]].mean()
        winners = by_district.loc[by_district.groupby("district_id")["rmse_mm"].idxmin(), "model"].value_counts()
        for model in group["models"]:
            assert model["mae_mm"] == mae[model["model"]]
            assert means.at[model["model"], "rmse_mm"] == pytest.approx(model["score_mm"], rel=1e-12)
            assert means.at[model["model"], "mae_mm"] == pytest.approx(model["mae_mm"], rel=1e-12)
            assert winners.get(model["model"], 0) == model["district_wins"]
        assert (by_district["mae_mm"] <= by_district["rmse_mm"] + 1e-9).all()


def test_the_model_shown_comes_first(result):
    for group in result["groups"]:
        assert group["models"][0]["model"] == config.MODEL_SHOWN


def test_the_two_sentences_are_the_accuracy_reports_own(result):
    groundwater, _ = clean.split_combined()
    report = evaluate.build_report(clean.build_backtest_rows(), clean.build_accuracy_rows(),
                                   clean.build_forecast_rows(), clean.read_forecast_run(), groundwater)
    assert result["verdict"] in report
    assert result["choice_check"] in report


def test_every_model_has_every_horizon_year_and_a_coverage_only_with_a_band(result):
    by_year = result["by_horizon_year"]
    assert [(row["horizon_year"], row["model"]) for row in by_year] == [
        (year, model) for year in HORIZON_YEARS for model in model_choice.MODELS]
    for row in by_year:
        assert (row["coverage_pct"] is None) == (row["model"] not in config.MODELS_WITH_BAND)


def test_the_yearly_figures_are_the_middle_districts_from_the_reporting_cut_offs(rows, result):
    accuracy = rows[1]
    rmse = evaluate.middle_district(accuracy, "rmse_mm")
    mae = evaluate.middle_district(accuracy, "mae_mm")
    for row in result["by_horizon_year"]:
        assert row["median_rmse_mm"] == rmse.at[row["horizon_year"], row["model"]]
        assert row["median_mae_mm"] == mae.at[row["horizon_year"], row["model"]]


def made_up_comparison(choosing, reporting):
    return {"groups": [{"group": group, "models": [{"model": model, "score_mm": score} for model, score in
                                                    group_scores.items()]}
                       for group, group_scores in ((model_choice.CHOOSING, choosing),
                                                   (model_choice.REPORTING, reporting))]}


def scores(arima, prophet, naive):
    return {config.MODEL_ARIMA: arima, config.MODEL_PROPHET: prophet, config.MODEL_SEASONAL_NAIVE: naive}


def test_the_rule_on_the_real_results_is_the_outcome_the_project_owner_decided_on(result):
    outcome = model_choice.rule_outcome(result)
    assert (outcome["chosen"], outcome["best_on_reporting"], outcome["winner"]) == (
        config.MODEL_ARIMA, config.MODEL_ARIMA, config.MODEL_ARIMA)
    assert outcome["confirmed"] and outcome["stop_reasons"] == []
    assert config.MODEL_SHOWN == config.MODEL_ARIMA


def test_the_rule_chooses_on_the_choosing_cut_offs_and_confirms_on_the_reporting_ones():
    outcome = model_choice.rule_outcome(made_up_comparison(scores(9, 8, 10), scores(15, 14, 16)))
    assert (outcome["chosen"], outcome["winner"]) == (config.MODEL_PROPHET, config.MODEL_PROPHET)


def test_the_rule_stops_when_the_two_groups_disagree():
    outcome = model_choice.rule_outcome(made_up_comparison(scores(9, 8, 10), scores(14, 15, 16)))
    assert outcome["winner"] is None and not outcome["confirmed"]
    assert "disagree" in outcome["stop_reasons"][0]


def test_the_rule_never_makes_seasonal_naive_the_model_shown():
    outcome = model_choice.rule_outcome(made_up_comparison(scores(8, 9, 10), scores(15, 16, 14)))
    assert outcome["winner"] is None
    assert outcome["naive_lower_than_chosen"] == {model_choice.CHOOSING: False, model_choice.REPORTING: True}


def test_the_rule_never_counts_seasonal_naive_as_a_candidate_even_with_the_lowest_score():
    outcome = model_choice.rule_outcome(made_up_comparison(scores(9, 8, 7), scores(15, 14, 13)))
    assert (outcome["chosen"], outcome["best_on_reporting"]) == (config.MODEL_PROPHET, config.MODEL_PROPHET)
    assert outcome["winner"] is None
    assert outcome["naive_lower_than_chosen"] == {model_choice.CHOOSING: True, model_choice.REPORTING: True}


MADE_UP_DISTRICTS = 20


def first_day(month):
    return pd.Period(month, freq="M").to_timestamp().date()


def made_up_backtest(arima_miss_mm, inside_rows=None, naive_miss_mm=2.0, prophet_miss_mm=0.1):
    rows = []
    for origin in (config.TUNING_ORIGINS[0], config.REPORTING_ORIGINS[0]):
        inside_left = len(arima_miss_mm) * config.RELIABLE_BLOCK_MONTHS if inside_rows is None else inside_rows
        for district_id, miss in enumerate(arima_miss_mm, start=1):
            for horizon_month in range(1, config.RELIABLE_BLOCK_MONTHS + 1):
                same = {"district_id": district_id, "origin": first_day(origin), "horizon_month": horizon_month,
                        "month": first_day(pd.Period(origin, freq="M") + horizon_month), "actual_mm": 100.0}
                lower, upper = (90.0, 110.0) if inside_left > 0 else (120.0, 130.0)
                inside_left -= 1
                rows += [{**same, "model": config.MODEL_ARIMA, "predicted_mm": 100.0 + miss,
                          "lower_mm": lower, "upper_mm": upper},
                         {**same, "model": config.MODEL_SEASONAL_NAIVE, "predicted_mm": 100.0 + naive_miss_mm,
                          "lower_mm": float("nan"), "upper_mm": float("nan")},
                         {**same, "model": config.MODEL_PROPHET, "predicted_mm": 100.0 + prophet_miss_mm,
                          "lower_mm": 90.0, "upper_mm": 110.0}]
    return pd.DataFrame(rows)


@pytest.mark.parametrize("beating, reliable", [(18, True), (17, False)])
def test_a_block_needs_18_districts_where_the_model_shown_beats_seasonal_naive(beating, reliable):
    assert (config.RELIABLE_YARDSTICK, config.RELIABLE_MIN_DISTRICTS) == (config.MODEL_SEASONAL_NAIVE, 18)
    misses = [1.0] * beating + [3.0] * (MADE_UP_DISTRICTS - beating)
    blocks = model_choice.reliability_blocks(made_up_backtest(misses))
    assert blocks["group"].tolist() == [model_choice.CHOOSING, model_choice.REPORTING]
    assert (blocks["first_month"].tolist(), blocks["last_month"].tolist()) == ([1, 1], [3, 3])
    assert blocks["beats_yardstick"].tolist() == [beating, beating]
    assert blocks["reliable"].tolist() == [reliable, reliable]


def test_a_tie_with_seasonal_naive_is_no_win():
    blocks = model_choice.reliability_blocks(made_up_backtest([1.0] * MADE_UP_DISTRICTS, naive_miss_mm=1.0))
    assert blocks["beats_yardstick"].tolist() == [0, 0]
    assert not blocks["reliable"].any()


@pytest.mark.parametrize("prophet_miss_mm", [0.1, 50.0])
def test_prophets_errors_have_no_part_in_the_reliability_rule(prophet_miss_mm):
    blocks = model_choice.reliability_blocks(made_up_backtest([1.0] * MADE_UP_DISTRICTS,
                                                              prophet_miss_mm=prophet_miss_mm))
    assert blocks["beats_yardstick"].tolist() == [MADE_UP_DISTRICTS] * 2
    assert blocks["reliable"].all()


@pytest.mark.parametrize("inside_rows, reliable", [(42, True), (41, False)])
def test_the_band_must_hold_the_real_value_at_least_70_percent_of_the_time(inside_rows, reliable):
    assert config.RELIABLE_MIN_COVERAGE_PCT == 70
    blocks = model_choice.reliability_blocks(made_up_backtest([1.0] * MADE_UP_DISTRICTS, inside_rows=inside_rows))
    forecasts = MADE_UP_DISTRICTS * config.RELIABLE_BLOCK_MONTHS
    assert blocks["forecasts"].tolist() == [forecasts, forecasts]
    assert blocks["coverage_pct"].tolist() == pytest.approx([inside_rows / forecasts * 100] * 2)
    assert blocks["reliable"].tolist() == [reliable, reliable]


def test_a_block_must_pass_on_both_groups_of_cut_offs():
    rows = made_up_backtest([1.0] * MADE_UP_DISTRICTS)
    rows.loc[(rows["model"] == config.MODEL_ARIMA) & evaluate.from_tuning_cutoff(rows), "predicted_mm"] = 103.0
    blocks = model_choice.reliability_blocks(rows)
    assert blocks.set_index("group")["reliable"].to_dict() == {model_choice.CHOOSING: False,
                                                               model_choice.REPORTING: True}
    assert model_choice.reliable_horizon(blocks) == 0


def test_the_score_in_a_block_is_the_backtest_score():
    blocks = model_choice.reliability_blocks(made_up_backtest([1.0] * 10 + [3.0] * 10, naive_miss_mm=2.5))
    assert blocks[f"score_{config.MODEL_ARIMA}"].tolist() == pytest.approx([2.0, 2.0])
    assert blocks[f"score_{config.MODEL_SEASONAL_NAIVE}"].tolist() == pytest.approx([2.5, 2.5])


def made_up_blocks(reliable_by_block):
    return pd.DataFrame([{"group": group, "block": block, "reliable": reliable}
                         for block, flags in reliable_by_block.items()
                         for group, reliable in zip((model_choice.CHOOSING, model_choice.REPORTING), flags)])


@pytest.mark.parametrize("reliable_by_block, months", [
    ({1: (True, False), 2: (True, True)}, 0),
    ({1: (True, True), 2: (True, True), 3: (False, True), 4: (True, True)}, 6),
    ({block: (True, True) for block in range(1, 21)}, 60),
])
def test_h_ends_with_the_last_reliable_block_before_the_first_that_is_not(reliable_by_block, months):
    assert config.RELIABLE_BLOCK_MONTHS == 3
    assert model_choice.reliable_horizon(made_up_blocks(reliable_by_block)) == months


@pytest.mark.parametrize("table", [made_up_blocks({1: (True, True)}).iloc[:1],
                                   made_up_blocks({2: (True, True)})])
def test_a_missing_block_or_group_never_counts_as_a_pass(table):
    with pytest.raises(ValueError, match="both groups"):
        model_choice.reliable_horizon(table)


def test_the_flood_months_are_left_out_from_july_2022_on():
    rows = pd.DataFrame({"month": [first_day(month) for month in ("2022-05", "2022-06", "2022-07", "2024-01")]})
    assert model_choice.without_flood_months(rows)["month"].tolist() == [first_day("2022-05"), first_day("2022-06")]


def test_the_report_says_which_condition_failed_on_which_group():
    rows = made_up_backtest([1.0] * 17 + [3.0] * 3, inside_rows=41)
    blocks = model_choice.reliability_blocks(rows)
    decided, each = model_choice.horizon_sentences(blocks, model_choice.reliable_horizon(blocks))
    assert decided.startswith("Not even months 1 to 3 were reliable: on the choosing cut-offs, ARIMA beat "
                              "Seasonal naive in only 17 of 35 districts, where 18 are needed; on the choosing "
                              "cut-offs, its 80% band held the real value only 68.3% of the time, where 70% is "
                              "needed; on the reporting cut-offs")
    assert each.startswith("Taken one group at a time, 0 of 1 blocks passed")


@pytest.fixture(scope="module")
def reliability(rows):
    return model_choice.reliability_blocks(rows[0])


def test_the_reliability_test_holds_every_block_and_forecast_of_both_groups(reliability):
    blocks = list(range(1, config.FORECAST_HORIZON_MONTHS // config.RELIABLE_BLOCK_MONTHS + 1))
    assert reliability.groupby("group")["block"].apply(list).to_dict() == {model_choice.CHOOSING: blocks,
                                                                           model_choice.REPORTING: blocks}
    for group, origins in model_choice.GROUP_CUTOFFS.items():
        forecasts = len(config.DISTRICT_NAMES) * len(origins) * config.RELIABLE_BLOCK_MONTHS
        assert (reliability.loc[reliability["group"] == group, "forecasts"] == forecasts).all()


@pytest.fixture(scope="module")
def blocks_by_hand():
    squared_misses, inside = defaultdict(float), defaultdict(list)
    with open(config.BACKTEST_CSV, encoding="utf-8", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            group = model_choice.CHOOSING if row["origin"] in config.TUNING_ORIGINS else model_choice.REPORTING
            block = (int(row["horizon_month"]) + 2) // 3
            miss = float(row["predicted_mm"]) - float(row["actual_mm"])
            squared_misses[group, block, row["model"], row["district_id"]] += miss ** 2
            if row["model"] == "arima":
                inside[group, block].append(float(row["lower_mm"]) <= float(row["actual_mm"]) <= float(row["upper_mm"]))
    return {(group, block): (sum(squared_misses[group, block, "arima", str(district)]
                                 < squared_misses[group, block, "seasonal_naive", str(district)]
                                 for district in range(1, 36)), 100 * sum(held) / len(held))
            for (group, block), held in inside.items()}


def test_every_block_is_the_one_a_count_by_hand_gives(reliability, blocks_by_hand):
    assert len(reliability) == len(blocks_by_hand) == 2 * 20
    for row in reliability.itertuples():
        districts_won, coverage_pct = blocks_by_hand[row.group, row.block]
        assert row.beats_yardstick == districts_won, (row.group, row.block)
        assert row.coverage_pct == pytest.approx(coverage_pct), (row.group, row.block)
        assert row.reliable == (districts_won >= 18 and coverage_pct >= 70), (row.group, row.block)


def test_the_reliable_horizon_is_the_one_a_count_by_hand_gives(result, reliability, blocks_by_hand):
    by_hand = 0
    for block in range(1, 21):
        if not all(blocks_by_hand[group, block][0] >= 18 and blocks_by_hand[group, block][1] >= 70
                   for group in (model_choice.CHOOSING, model_choice.REPORTING)):
            break
        by_hand = 3 * block
    assert model_choice.reliable_horizon(reliability) == by_hand
    assert result["reliable_horizon"]["horizon_months"] == by_hand


def test_the_flood_check_keeps_the_official_figures_and_only_leaves_months_out(rows, reliability):
    flood = model_choice.flood_check(rows[0])
    official = reliability[reliability["group"] == model_choice.REPORTING].reset_index(drop=True)
    for column in ("forecasts", "beats_yardstick", "coverage_pct", f"score_{config.MODEL_SHOWN}"):
        assert flood[column].tolist() == official[column].tolist()
    assert (flood["forecasts_without_floods"] <= flood["forecasts"]).all()
    assert (flood["forecasts_without_floods"] > 0).all()


def test_the_report_gives_h_and_its_reason_from_the_saved_results(rows, result, reliability):
    horizon = model_choice.reliable_horizon(reliability)
    text = model_choice.build_horizon_report(reliability, model_choice.flood_check(rows[0]), horizon)
    assert f"**H = {horizon} months.**" in text
    assert result["reliable_horizon"]["reason"] in text

"""Tests for core/analysis.py and core/plots.py. No database is needed here.

The expected numbers are worked out by hand, or by plain Python that shares no code with the analysis.
"""

import csv
import itertools
import math
import re
import statistics
from collections import defaultdict

import pandas as pd
import pytest

from core import analysis, clean, config, plots

# A made-up yearly cycle, so a test can prove that the cycle itself is never mistaken for a trend
YEARLY_CYCLE = [5, 9, 2, 7, 1, 8, 3, 6, 4, 0, 10, 11]
MONTHS_IN_RECORD = len(clean.expected_months())  # The real record (284 months from step A4); also the made-up series
PNG_SIGNATURE = b"\x89PNG"


def monthly_table(values, value_column="gws_mm", first_month="2003-02", district_id=1):
    """Make a one-district monthly table, shaped like the ones clean.split_combined returns."""
    months = pd.period_range(first_month, periods=len(values), freq="M")
    return pd.DataFrame({"district_id": district_id, "month": [month.to_timestamp().date() for month in months],
                         value_column: values})


def yearly_totals_table(totals, first_month="2022-06"):
    """Make a rainfall table whose 12-month windows add up to the given totals."""
    return monthly_table([total / 12 for total in totals for _ in range(12)], "rain_mm", first_month)


def single_trend(values, test=analysis.seasonal_test):
    """Run a trend test on one made-up series; return its row."""
    return analysis.trend_rows(analysis.monthly_matrix(monthly_table(values), "gws_mm"), "made_up", test).iloc[0]


def read_points(column):
    """Return {district_id: [(year, calendar month, value), ...]}, read with Python's csv reader on purpose."""
    points = defaultdict(list)
    with open(config.COMBINED_CSV, encoding="utf-8", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            points[int(row["district_id"])].append((int(row["month"][:4]), int(row["month"][5:]), float(row[column])))
    return points


def p_value_by_hand(s, variance):
    """Take a Mann-Kendall score and its variance; return the two-sided p-value, by the published formula."""
    z_value = 0 if s == 0 else (s - math.copysign(1, s)) / math.sqrt(variance)
    return 2 * (1 - statistics.NormalDist().cdf(abs(z_value)))


def seasonal_test_by_hand(points):
    """Take (year, calendar month, value) points; return the Seasonal Mann-Kendall slope and p-value.

    Every pair of the same calendar month counts once, and no month is left out.
    """
    by_month = defaultdict(list)
    for year, month, value in points:
        by_month[month].append((year, value))
    slopes, s, variance = [], 0, 0
    for pairs in by_month.values():
        count = len(pairs)
        variance += count * (count - 1) * (2 * count + 5) / 18
        for (year_a, value_a), (year_b, value_b) in itertools.combinations(pairs, 2):
            slopes.append((value_b - value_a) / (year_b - year_a))
            s += (value_b > value_a) - (value_b < value_a)
    return statistics.median(slopes), p_value_by_hand(s, variance)


def whole_year_totals_by_hand(points):
    """Take one district's (year, calendar month, value) points, every month in order; return the totals of the whole
    12-month windows that end in the newest month (June to May while the data end in May), oldest first."""
    values = [value for _, _, value in points]
    values = values[len(values) % 12:]  # The part-year at the start makes no whole window
    return [sum(values[start:start + 12]) for start in range(0, len(values), 12)]


def annual_test_by_hand(totals):
    """Take totals in order; return the Mann-Kendall slope and p-value."""
    pairs = list(itertools.combinations(enumerate(totals), 2))
    slopes = [(value_b - value_a) / (index_b - index_a) for (index_a, value_a), (index_b, value_b) in pairs]
    s = sum((value_b > value_a) - (value_b < value_a) for (_, value_a), (_, value_b) in pairs)
    count = len(totals)
    return statistics.median(slopes), p_value_by_hand(s, count * (count - 1) * (2 * count + 5) / 18)


def evidence_with(tubewell_rho=-0.5, tubewell_p=0.01, rainfall_p=0.5, held_p=0.5, robust_p=0.01):
    """Make evidence rows holding the given results, for testing the wording rules."""
    rows = [(config.TEST_TUBEWELLS, tubewell_rho, tubewell_p, False),
            (config.TEST_TUBEWELLS, tubewell_rho, robust_p, True),
            (config.TEST_RAINFALL_ANNUAL, 0.5, rainfall_p, False),
            (config.TEST_RAINFALL_MONTHLY, 0.1, 0.9, False),
            (config.TEST_TUBEWELLS_HOLDING_LATITUDE, -0.1, held_p, False)]
    return pd.DataFrame(rows, columns=["test_name", "spearman_rho", "p_value", "excludes_boundary_mismatch"])


@pytest.fixture(scope="module")
def tables():
    """Calculate everything once from the real project files; return it by name."""
    groundwater, rainfall = clean.split_combined()
    demand_rows = clean.build_demand_rows()
    latitudes = analysis.district_latitudes(clean.build_district_rows())
    trends = analysis.build_trend_rows(groundwater, rainfall)
    return {"groundwater": groundwater, "rainfall": rainfall, "demand": demand_rows, "latitudes": latitudes,
            "trends": trends, "evidence": analysis.build_evidence_rows(trends, demand_rows, latitudes),
            "inputs": analysis.evidence_inputs(trends, demand_rows, latitudes),
            "deficit": analysis.rainfall_deficit_rows(rainfall), "checks": analysis.groundwater_checks(groundwater)}


@pytest.fixture(scope="module")
def run_folder(tmp_path_factory):
    """Run the whole analysis once on the real files, into a temporary folder; return that folder."""
    folder = tmp_path_factory.mktemp("analysis")
    analysis.run_analysis(report_path=folder / "report.md", figures_dir=folder)
    return folder


@pytest.fixture(scope="module")
def report(run_folder):
    return (run_folder / "report.md").read_text(encoding="utf-8")


# --- Arranging the data ---

def test_matrix_sorts_months_even_if_rows_are_shuffled():
    table = monthly_table([1, 2, 3, 4]).iloc[[2, 0, 3, 1]]
    assert analysis.monthly_matrix(table, "gws_mm").iloc[0].tolist() == [1, 2, 3, 4]


def test_matrix_keeps_an_empty_column_for_a_missing_month():
    table = monthly_table([1, 2, 3, 4]).drop(index=1)
    matrix = analysis.monthly_matrix(table, "gws_mm")
    assert matrix.shape == (1, 4)
    assert pd.isna(matrix.iloc[0, 1])


def test_twelve_month_windows_end_at_the_newest_month_and_leave_out_the_part_year_at_the_start(tables):
    totals = analysis.twelve_month_totals(tables["rainfall"])
    newest = pd.Period(config.LAST_MONTH, "M")
    # The earliest window that ends in the newest month's calendar month and holds 12 real months
    first_end = newest - 12 * ((newest - (pd.Period(config.FIRST_MONTH, "M") + 11)).n // 12)
    assert totals.shape == (35, (newest - first_end).n // 12 + 1)
    assert str(totals.columns[0]) == str(first_end)
    assert str(totals.columns[-1]) == config.LAST_MONTH


@pytest.mark.parametrize("district_id", [1, 28, 35])
def test_twelve_month_totals_match_a_sum_by_hand(tables, district_id):
    expected = whole_year_totals_by_hand(read_points("rain_mm")[district_id])
    found = analysis.twelve_month_totals(tables["rainfall"]).loc[district_id]
    assert found.tolist() == pytest.approx(expected)


# --- Trends ---

@pytest.mark.parametrize("mm_per_year, expected_trend", [(3.0, "increasing"), (-2.0, "decreasing")])
def test_steady_change_gives_exactly_that_slope_per_year_not_per_month(mm_per_year, expected_trend):
    values = [YEARLY_CYCLE[month % 12] + mm_per_year * month / 12 for month in range(MONTHS_IN_RECORD)]
    row = single_trend(values)
    assert row["sen_slope_mm_per_year"] == pytest.approx(mm_per_year)
    assert row["trend"] == expected_trend
    assert row["mk_p_value"] < 0.001


def test_a_repeating_yearly_cycle_is_not_a_trend():
    row = single_trend([YEARLY_CYCLE[month % 12] for month in range(MONTHS_IN_RECORD)])
    assert row["sen_slope_mm_per_year"] == 0
    assert row["trend"] == "no trend"
    assert row["mk_p_value"] == 1


def test_a_missing_month_does_not_shift_later_values_into_the_wrong_calendar_month():
    values = [YEARLY_CYCLE[month % 12] + 3.0 * month / 12 for month in range(MONTHS_IN_RECORD)]
    table = monthly_table(values).drop(index=100)
    row = analysis.trend_rows(analysis.monthly_matrix(table, "gws_mm"), "made_up", analysis.seasonal_test).iloc[0]
    assert row["sen_slope_mm_per_year"] == pytest.approx(3.0)


@pytest.mark.parametrize("column, variable", [("gws_mm", config.VARIABLE_GROUNDWATER),
                                              ("rain_mm", config.VARIABLE_RAINFALL_MONTHLY)])
def test_seasonal_results_match_a_calculation_by_hand_for_every_district_using_all_months(tables, column, variable):
    stored = tables["trends"][tables["trends"]["variable"] == variable].set_index("district_id")
    for district_id, points in read_points(column).items():
        assert len(points) == MONTHS_IN_RECORD
        slope, p_value = seasonal_test_by_hand(points)
        assert stored.loc[district_id, "sen_slope_mm_per_year"] == pytest.approx(slope)
        assert stored.loc[district_id, "mk_p_value"] == pytest.approx(p_value, abs=1e-9)


def test_whole_year_rainfall_results_match_a_calculation_by_hand_for_every_district(tables):
    stored = tables["trends"][tables["trends"]["variable"] == config.VARIABLE_RAINFALL_ANNUAL].set_index("district_id")
    for district_id, points in read_points("rain_mm").items():
        slope, p_value = annual_test_by_hand(whole_year_totals_by_hand(points))
        assert stored.loc[district_id, "sen_slope_mm_per_year"] == pytest.approx(slope)
        assert stored.loc[district_id, "mk_p_value"] == pytest.approx(p_value, abs=1e-9)


def test_trend_label_follows_the_slope_sign_and_the_p_value(tables):
    trends = tables["trends"]
    significant = trends["mk_p_value"] < config.SIGNIFICANCE_LEVEL
    assert (trends.loc[~significant, "trend"] == "no trend").all()
    assert (trends.loc[significant & (trends["sen_slope_mm_per_year"] < 0), "trend"] == "decreasing").all()
    assert (trends.loc[significant & (trends["sen_slope_mm_per_year"] > 0), "trend"] == "increasing").all()


def test_trend_rows_are_sorted_and_have_one_row_per_district_per_measure(tables):
    trends = tables["trends"]
    assert len(trends) == 105
    assert not trends.duplicated(["district_id", "variable"]).any()
    assert trends.equals(trends.sort_values(["district_id", "variable"], ignore_index=True))


def test_corrected_test_treats_identical_months_as_one_piece_of_evidence_per_year():
    """If all 12 months of a year are equal, the corrected test must reduce to a plain test on the yearly values."""
    yearly = [3, 1, 4, 2, 6, 5, 8, 7, 9, 12, 10, 11, 14, 13, 15, 18, 16, 17, 20, 19, 21, 23, 22]
    groundwater = monthly_table([value for value in yearly for _ in range(12)]).assign(grace_gap=0)
    pairs = list(itertools.combinations(yearly, 2))
    s = sum((later > earlier) - (later < earlier) for earlier, later in pairs)
    count = len(yearly)
    # This form of the test has no continuity correction
    z_value = s / math.sqrt(count * (count - 1) * (2 * count + 5) / 18)
    expected = 2 * (1 - statistics.NormalDist().cdf(abs(z_value)))
    found = analysis.groundwater_checks(groundwater).iloc[0]["corrected_p_value"]
    assert found == pytest.approx(expected, abs=1e-9)
    assert single_trend([value for value in yearly for _ in range(12)])["mk_p_value"] < found


def test_gap_free_slope_ignores_the_gap_months():
    values = [month / 12 for month in range(MONTHS_IN_RECORD)]
    table = monthly_table(values).assign(grace_gap=0)
    table.loc[100:110, "grace_gap"] = 1
    table.loc[100:110, "gws_mm"] = 10_000  # Wild values that only a gap-free calculation can ignore
    row = analysis.groundwater_checks(table).iloc[0]
    assert row["slope_without_gap_months"] == pytest.approx(1.0)


# --- Rainfall deficit ---

@pytest.mark.parametrize("totals, expected", [
    ([10, 30, 40, 20], 37.5),  # Beats 1 of 4, ties itself: (25 + 50) / 2
    ([30, 40, 20, 10], 12.5),  # Driest on record: (0 + 25) / 2
    ([10, 20, 30, 40], 87.5),  # Wettest on record: (75 + 100) / 2
])
def test_percentile_by_hand(totals, expected):
    row = analysis.rainfall_deficit_rows(yearly_totals_table(totals)).iloc[0]
    assert row["percentile"] == pytest.approx(expected)
    assert row["latest_12_month_mm"] == pytest.approx(totals[-1])
    assert row["average_12_month_mm"] == pytest.approx(sum(totals) / len(totals))
    assert row["windows_compared"] == 4


def test_part_year_at_the_start_does_not_join_the_history():
    whole = yearly_totals_table([10, 30, 40, 20], first_month="2022-06")
    part = monthly_table([500, 500, 500, 500], "rain_mm", first_month="2022-02")
    row = analysis.rainfall_deficit_rows(pd.concat([part, whole], ignore_index=True)).iloc[0]
    assert row["windows_compared"] == 4
    assert row["percentile"] == pytest.approx(37.5)


def test_incomplete_newest_window_stops_with_a_clear_error():
    table = yearly_totals_table([10, 30, 40, 20])
    table.loc[table.index[-1], "rain_mm"] = float("nan")
    with pytest.raises(clean.DataValidationError, match="newest 12 months are incomplete"):
        analysis.rainfall_deficit_rows(table)


def test_real_deficit_matches_a_calculation_by_hand(tables):
    deficit = tables["deficit"].set_index("district_id")
    assert len(deficit) == 35
    assert (deficit["windows_compared"] == 23).all()
    for district_id, points in read_points("rain_mm").items():
        totals = whole_year_totals_by_hand(points)
        below = sum(total < totals[-1] for total in totals)
        at_or_below = sum(total <= totals[-1] for total in totals)
        expected = (below + at_or_below) / 2 / len(totals) * 100
        assert deficit.loc[district_id, "percentile"] == pytest.approx(expected)


# --- Evidence test ---

def test_spearman_row_by_hand():
    """Rank differences 1, 1, 1, 1, 0: rho = 1 - 6 x 4 / (5 x 24) = 0.8. t = 2.309 on 3 degrees of freedom: p = 0.104.

    The p-value uses the same t-distribution approximation that SciPy documents for this test.
    """
    row = analysis.spearman_row("made_up", [1, 2, 3, 4, 5], [2, 1, 4, 3, 5])
    assert row["spearman_rho"] == pytest.approx(0.8)
    assert row["p_value"] == pytest.approx(0.104, abs=0.001)
    assert row["n_districts"] == 5
    assert row["excludes_boundary_mismatch"] is False


def test_holding_fixed_row_by_hand():
    """(0.5 - 0.25) / (0.75) = 1/3. t = 1/3 x sqrt(32 / (8/9)) = 2.0 on 32 degrees of freedom: p = 0.054."""
    half = {"spearman_rho": 0.5, "n_districts": 35}
    row = analysis.holding_fixed_row("made_up", half, half, half)
    assert row["spearman_rho"] == pytest.approx(1 / 3)
    assert row["p_value"] == pytest.approx(0.054, abs=0.001)


@pytest.mark.parametrize("test_name, x_column", [
    (config.TEST_TUBEWELLS, "tubewells_per_100_km2"),
    (config.TEST_POPULATION, "pop_density_per_km2"),
    (config.TEST_RAINFALL_ANNUAL, config.VARIABLE_RAINFALL_ANNUAL),
    (config.TEST_RAINFALL_MONTHLY, config.VARIABLE_RAINFALL_MONTHLY),
    (config.TEST_SLOPE_LATITUDE, "latitude"),
])
def test_real_rho_matches_pandas_own_calculation(tables, test_name, x_column):
    """pandas works out Spearman's rho with its own code, separate from SciPy's."""
    inputs = tables["inputs"]
    row = analysis.evidence_row(tables["evidence"], test_name)
    by_pandas = inputs[config.VARIABLE_GROUNDWATER].corr(inputs[x_column], method="spearman")
    assert row["spearman_rho"] == pytest.approx(by_pandas)
    assert row["n_districts"] == 35


def test_inputs_join_the_right_values_to_the_right_districts(tables):
    inputs = tables["inputs"].set_index("district")
    # Figures read from demand_by_district.csv and the part-03 record by eye
    assert inputs.loc["Killa Abdullah", "tubewells_per_100_km2"] == 595.59
    assert inputs.loc["Quetta", "pop_density_per_km2"] == 691.61
    # Balochistan runs from about 25 degrees north at the coast to about 32 at Zhob
    assert inputs.loc["Gwadar", "latitude"] < 26 < 31 < inputs.loc["Zhob", "latitude"]


def test_robustness_test_leaves_out_exactly_the_8_districts(tables):
    inputs = tables["inputs"]
    kept = inputs[~inputs["district"].isin(config.BOUNDARY_MISMATCH_DISTRICTS)]
    row = analysis.evidence_row(tables["evidence"], config.TEST_TUBEWELLS, excludes_boundary_mismatch=True)
    assert row["n_districts"] == len(kept) == 27
    assert row["spearman_rho"] == pytest.approx(
        kept[config.VARIABLE_GROUNDWATER].corr(kept["tubewells_per_100_km2"], method="spearman"))


def test_config_lists_exactly_the_districts_the_demand_script_reports():
    notes = (config.PROCESSED_DIR / "demand_data_notes.md").read_text(encoding="utf-8")
    reported = re.findall(r"([A-Z][A-Za-z ]+) \(map [\d,]+ vs PBS", notes)
    assert tuple(sorted(name.strip() for name in reported)) == config.BOUNDARY_MISMATCH_DISTRICTS


def test_only_test_1_is_repeated_without_the_8_districts(tables):
    repeated = tables["evidence"][tables["evidence"]["excludes_boundary_mismatch"]]
    assert repeated["test_name"].tolist() == [config.TEST_TUBEWELLS]


def test_evidence_rows_are_sorted_as_the_database_returns_them(tables):
    evidence = tables["evidence"]
    assert evidence.equals(evidence.sort_values(["test_name", "excludes_boundary_mismatch"], ignore_index=True))


# The recorded results, by the newest month of the files in use: Part 4 on the v2 files, step A4 on the update to
# 2026-09. If the method changes by accident, the test fails; a new data update adds its own record.
RECORDED_RESULTS = {
    "2026-05": {
        "evidence": [(config.TEST_TUBEWELLS, False, -0.447, 0.0071), (config.TEST_TUBEWELLS, True, -0.420, 0.0291),
                     (config.TEST_POPULATION, False, -0.105, 0.5465),
                     (config.TEST_RAINFALL_ANNUAL, False, 0.550, 0.0006),
                     (config.TEST_RAINFALL_MONTHLY, False, 0.134, 0.4432),
                     (config.TEST_SLOPE_LATITUDE, False, -0.855, 0.0),
                     (config.TEST_TUBEWELLS_LATITUDE, False, 0.501, 0.0022),
                     (config.TEST_TUBEWELLS_HOLDING_LATITUDE, False, -0.042, 0.8146)],
        "groundwater_labels": {"decreasing": 21, "increasing": 4, "no trend": 10},
        "rainfall_labels": {"decreasing": 0, "increasing": 7, "no trend": 28},
        "corrected": 10,
    },
    "2026-09": {
        "evidence": [(config.TEST_TUBEWELLS, False, -0.463, 0.0051), (config.TEST_TUBEWELLS, True, -0.447, 0.0194),
                     (config.TEST_POPULATION, False, -0.116, 0.5086),
                     (config.TEST_RAINFALL_ANNUAL, False, 0.641, 0.0),
                     (config.TEST_RAINFALL_MONTHLY, False, 0.090, 0.6064),
                     (config.TEST_SLOPE_LATITUDE, False, -0.861, 0.0),
                     (config.TEST_TUBEWELLS_LATITUDE, False, 0.501, 0.0022),
                     (config.TEST_TUBEWELLS_HOLDING_LATITUDE, False, -0.071, 0.6879)],
        "groundwater_labels": {"decreasing": 22, "increasing": 3, "no trend": 10},
        "rainfall_labels": {"decreasing": 0, "increasing": 1, "no trend": 34},
        "corrected": 10,
    },
}


def test_results_recorded_for_the_current_data(tables):
    """These numbers are the recorded result of Part 4. If the method changes by accident, this fails."""
    evidence = tables["evidence"]
    recorded = RECORDED_RESULTS[config.LAST_MONTH]
    for test_name, excludes, rho, p_value in recorded["evidence"]:
        row = analysis.evidence_row(evidence, test_name, excludes)
        assert row["spearman_rho"] == pytest.approx(rho, abs=0.001), test_name
        assert row["p_value"] == pytest.approx(p_value, abs=0.0001), test_name
    assert analysis.count_trends(tables["trends"], config.VARIABLE_GROUNDWATER) == recorded["groundwater_labels"]
    assert analysis.count_trends(tables["trends"], config.VARIABLE_RAINFALL_ANNUAL) == recorded["rainfall_labels"]
    assert int((tables["checks"]["corrected_p_value"] < config.SIGNIFICANCE_LEVEL).sum()) == recorded["corrected"]


# --- The wording rule ---

@pytest.mark.parametrize("arguments, allowed", [
    ({}, True),  # Test 1 significant and negative, test 3 not significant
    ({"tubewell_p": 0.2}, False),  # Test 1 not significant
    ({"tubewell_rho": 0.5}, False),  # Significant, but more tubewells would mean slower loss
    ({"rainfall_p": 0.01}, False),  # Rainfall matches too
    ({"tubewell_p": 0.05}, False),  # Exactly at the level is not below it
    ({"rainfall_p": 0.05}, True),  # Exactly at the level is not significant
])
def test_over_extraction_wording_rule(arguments, allowed):
    evidence = evidence_with(**arguments)
    assert analysis.over_extraction_wording_allowed(evidence) is allowed
    assert (analysis.evidence_conclusion(evidence) == config.OVER_EXTRACTION_SENTENCE) is allowed


def test_wording_rule_ignores_the_monthly_rainfall_and_the_repeat_without_8_districts():
    evidence = evidence_with(tubewell_p=0.2, robust_p=0.001)
    assert analysis.over_extraction_wording_allowed(evidence) is False


def test_each_conclusion_says_what_the_numbers_show():
    assert "no significant link" in analysis.evidence_conclusion(evidence_with(tubewell_p=0.2))
    assert "more slowly" in analysis.evidence_conclusion(evidence_with(tubewell_rho=0.5))
    assert "matching pattern as well" in analysis.evidence_conclusion(evidence_with(rainfall_p=0.01))


def test_each_geography_reading_says_what_the_numbers_show():
    assert "no tubewell link" in analysis.geography_conclusion(evidence_with(tubewell_p=0.2))
    assert "remains significant" in analysis.geography_conclusion(evidence_with(held_p=0.01))
    assert "cannot tell" in analysis.geography_conclusion(evidence_with(held_p=0.5))


def test_plain_reading_follows_sign_and_significance():
    assert "No significant link" in analysis.plain_reading({"p_value": 0.2, "spearman_rho": -0.5}, "x")
    assert "more negative" in analysis.plain_reading({"p_value": 0.01, "spearman_rho": -0.5}, "x")
    assert "less negative" in analysis.plain_reading({"p_value": 0.01, "spearman_rho": 0.5}, "x")


@pytest.mark.parametrize("rho, word", [(0.29, "Weak"), (-0.3, "Moderate"), (0.49, "Moderate"), (-0.5, "Strong")])
def test_correlation_size_words(rho, word):
    assert analysis.correlation_size(rho) == word


@pytest.mark.parametrize("p_value, shown", [(0.0, "<0.001"), (0.0009, "<0.001"), (0.001, "0.001"), (0.4432, "0.443")])
def test_p_values_are_never_shown_as_zero(p_value, shown):
    assert analysis.format_p(p_value) == shown


# --- Report ---

def test_saved_report_is_exactly_what_the_code_produces(run_folder):
    assert (run_folder / "report.md").read_bytes() == config.TREND_REPORT.read_bytes()


def test_report_uses_the_sentence_only_if_the_rule_allows_it(tables, report):
    assert (config.OVER_EXTRACTION_SENTENCE in report) == analysis.over_extraction_wording_allowed(tables["evidence"])


def test_report_names_every_district(report):
    for district in config.DISTRICT_NAMES:
        assert district in report


def test_report_marks_the_8_districts(report):
    for district in config.BOUNDARY_MISMATCH_DISTRICTS:
        assert f"{district} †" in report


def test_report_follows_the_project_wording_rules(report):
    assert "caused by" not in report.lower()
    assert not re.search(r"\bAI\b", report)
    assert "stored water in mm, not depth to the water table" in report
    assert "not a single-well measurement" in report
    assert "NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS" in report


def test_report_states_all_three_tests_and_the_repeat(report):
    for label in ("1. Tubewells per 100 km²", "without the 8 boundary-mismatch districts", "2. Population per km²",
                  "whole-year totals (decides test 3)", "monthly (shown for comparison)"):
        assert label in report


def test_every_chart_in_the_report_exists(report):
    linked = re.findall(r"!\[[^\]]+\]\(\.\./figures/([^)]+)\)", report)
    assert len(linked) == len(analysis.EVIDENCE_CHARTS)
    for file_name in linked:
        assert (config.FIGURES_DIR / file_name).exists()


def test_largest_district_constant_matches_the_demand_file():
    areas = pd.read_csv(config.DEMAND_CSV).set_index("district")["area_km2_map"]
    assert areas.idxmax() == "Chagai"
    assert round(areas.max()) == config.LARGEST_DISTRICT_AREA_KM2
    assert config.LARGEST_DISTRICT_AREA_KM2 < config.GRACE_MEANINGFUL_AREA_KM2


# --- Charts ---

@pytest.mark.parametrize("chart", analysis.EVIDENCE_CHARTS, ids=lambda chart: chart["file"])
def test_chart_has_title_units_and_source_line(tables, chart):
    figure = plots.district_scatter(tables["inputs"], chart["x"], chart["title"], chart["x_label"], "statistics",
                                    chart["log_x"])
    axes = figure.axes[0]
    assert figure.get_suptitle() == chart["title"]
    assert axes.get_xlabel() == chart["x_label"]
    assert "mm of stored water per year" in axes.get_ylabel()
    assert config.SOURCE_LINE in figure.get_supxlabel()
    assert axes.get_title(loc="left") == "statistics"


def test_chart_marks_the_8_districts_with_their_own_points_and_legend(tables):
    figure = plots.district_scatter(tables["inputs"], "tubewells_per_100_km2", "t", "x", "s", log_x=True)
    axes = figure.axes[0]
    assert [len(points.get_offsets()) for points in axes.collections] == [27, 8]
    assert len(axes.get_legend().get_texts()) == 2


@pytest.mark.parametrize("chart", analysis.EVIDENCE_CHARTS, ids=lambda chart: chart["file"])
def test_district_names_on_a_chart_never_overlap_or_leave_it(tables, chart):
    figure = plots.district_scatter(tables["inputs"], chart["x"], chart["title"], chart["x_label"], "s", chart["log_x"])
    axes = figure.axes[0]
    renderer = figure.canvas.get_renderer()
    boxes = [name.get_window_extent(renderer) for name in axes.texts]
    assert len(boxes) >= config.FASTEST_FALLING_TO_LABEL - 1  # A name with no free side may be left out
    for first, second in itertools.combinations(boxes, 2):
        assert not first.overlaps(second)
    for box in boxes:
        assert axes.bbox.x0 <= box.x0 and box.x1 <= axes.bbox.x1


def test_all_charts_are_saved_as_png_files(run_folder):
    for chart in analysis.EVIDENCE_CHARTS:
        assert (run_folder / chart["file"]).read_bytes().startswith(PNG_SIGNATURE)


def test_saving_a_chart_creates_its_folder(tables, tmp_path):
    figure = plots.district_scatter(tables["inputs"], "latitude", "t", "x", "s")
    plots.save_chart(figure, tmp_path / "new_folder" / "chart.png")
    assert (tmp_path / "new_folder" / "chart.png").read_bytes().startswith(PNG_SIGNATURE)


def test_newest_month_line_depends_on_its_flag():
    facts = {"newest_month": "2026-08", "newest_month_flag": config.FLAG_OK, "newest_month_share_percent": 1.0}
    assert "is complete by its counts" in analysis.newest_month_line(facts)
    facts["newest_month_flag"] = config.FLAG_UNVERIFIED
    assert f"is flagged `{config.FLAG_UNVERIFIED}` and is included" in analysis.newest_month_line(facts)

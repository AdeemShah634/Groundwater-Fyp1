"""Trends, the rainfall deficit and the evidence test. Tables go in, tables come out; no database code here.

Run from the project root: python -m core.analysis
This writes the trend report and its charts. python -m core.db stores the trends and the tests in the database.
"""

import logging
import math
import time
from pathlib import Path

import pandas as pd
import pymannkendall
from scipy import stats
from shapely import wkt

from core import clean, config, plots

logger = logging.getLogger(__name__)

TREND_COLUMNS = ["district_id", "variable", "sen_slope_mm_per_year", "mk_p_value", "trend"]
EVIDENCE_COLUMNS = ["test_name", "n_districts", "spearman_rho", "p_value", "excludes_boundary_mismatch"]
DISTRICT_BY_ID = {district_id: name for name, district_id in clean.district_ids().items()}

# One chart per test: which value goes along the bottom, and how to name it
EVIDENCE_CHARTS = (
    {"test": config.TEST_TUBEWELLS, "x": "tubewells_per_100_km2", "file": "part-04-tubewells.png", "log_x": True,
     "title": "Groundwater trend against tubewell density", "x_label": "Tubewells per 100 km² (log scale)"},
    {"test": config.TEST_POPULATION, "x": "pop_density_per_km2", "file": "part-04-population.png", "log_x": True,
     "title": "Groundwater trend against population density", "x_label": "People per km² (log scale)"},
    {"test": config.TEST_RAINFALL_ANNUAL, "x": config.VARIABLE_RAINFALL_ANNUAL, "file": "part-04-rainfall-annual.png",
     "log_x": False, "title": "Groundwater trend against whole-year rainfall trend",
     "x_label": "Change in the 12-month rainfall total (mm per year)"},
    {"test": config.TEST_RAINFALL_MONTHLY, "x": config.VARIABLE_RAINFALL_MONTHLY,
     "file": "part-04-rainfall-monthly.png", "log_x": False,
     "title": "Groundwater trend against monthly rainfall trend",
     "x_label": "Change in a typical month's rainfall total (mm per year)"},
    {"test": config.TEST_SLOPE_LATITUDE, "x": "latitude", "file": "part-04-latitude.png", "log_x": False,
     "title": "Groundwater trend against north-south position",
     "x_label": "Latitude of the district's centre (degrees north)"},
)


# --- Arranging the data ---

def monthly_matrix(monthly, value_column):
    """Take a monthly table; return one row per district and one column per month, oldest first.

    The trend test finds calendar months by position, so a month with no value must keep an empty
    column. Without it, every later value would be compared with the wrong calendar month.
    """
    months = pd.to_datetime(monthly["month"]).dt.to_period("M")
    matrix = monthly.assign(month=months).pivot(index="district_id", columns="month", values=value_column)
    return matrix.reindex(columns=pd.period_range(months.min(), months.max(), freq="M"))


def twelve_month_totals(rainfall):
    """Take the rainfall table; return one row per district and one column per 12-month window, oldest first.

    Windows are counted back from the newest month, so each covers the same calendar months every year
    (June to May while the data ends in May), and each column is named by its last month. The earliest
    months do not fill a window and are left out: a part-year total cannot be compared with a whole year.
    A window with an empty month stays empty, so the gap is seen rather than added up as if it were dry.
    """
    matrix = monthly_matrix(rainfall, "rain_mm")
    months_per_year = config.MONTHS_PER_YEAR
    whole_years = matrix.iloc[:, len(matrix.columns) % months_per_year:]
    window_ends = [whole_years.columns[position - position % months_per_year + months_per_year - 1]
                   for position in range(len(whole_years.columns))]
    return whole_years.T.groupby(window_ends).sum(min_count=months_per_year).T


# --- Trends ---

def seasonal_test(values):
    """Take one district's values in month order; return the Seasonal Mann-Kendall result, with its slope per year.

    The library compares each calendar month only with the same month in other years (Septembers with
    Septembers), so the yearly cycle is not mistaken for a trend.
    """
    return pymannkendall.seasonal_test(values, period=config.MONTHS_PER_YEAR, alpha=config.SIGNIFICANCE_LEVEL)


def annual_test(values):
    """Take one district's 12-month totals in order; return the Mann-Kendall result, with its slope per year."""
    return pymannkendall.original_test(values, alpha=config.SIGNIFICANCE_LEVEL)


def trend_rows(matrix, variable, test):
    """Take one row of values per district and a trend test; return one trend row per district."""
    results = [test(values) for values in matrix.to_numpy()]
    return pd.DataFrame({
        "district_id": matrix.index,
        "variable": variable,
        "sen_slope_mm_per_year": [result.slope for result in results],
        "mk_p_value": [result.p for result in results],
        "trend": [result.trend for result in results],
    })


def build_trend_rows(groundwater, rainfall):
    """Take the two monthly tables; return one row per district per measure, sorted, ready for the database."""
    rows = pd.concat([
        trend_rows(monthly_matrix(groundwater, "gws_mm"), config.VARIABLE_GROUNDWATER, seasonal_test),
        trend_rows(twelve_month_totals(rainfall), config.VARIABLE_RAINFALL_ANNUAL, annual_test),
        trend_rows(monthly_matrix(rainfall, "rain_mm"), config.VARIABLE_RAINFALL_MONTHLY, seasonal_test),
    ])
    return rows.sort_values(["district_id", "variable"], ignore_index=True)[TREND_COLUMNS]


def groundwater_checks(groundwater):
    """Take the groundwater table; return the two extra checks per district, for the report only.

    corrected_p_value allows for neighbouring months being alike, which the plain seasonal test does not.
    The library's corrected test uses whole years only, so it leaves out the newest part-year. Its slope
    is the same as the plain test's. slope_without_gap_months leaves out the months between GRACE missions.
    """
    without_gap = groundwater.assign(gws_mm=groundwater["gws_mm"].where(groundwater["grace_gap"] == 0))
    matrix = monthly_matrix(groundwater, "gws_mm")
    corrected = [pymannkendall.correlated_seasonal_test(values, period=config.MONTHS_PER_YEAR)
                 for values in matrix.to_numpy()]
    gap_free = trend_rows(monthly_matrix(without_gap, "gws_mm"), config.VARIABLE_GROUNDWATER, seasonal_test)
    return pd.DataFrame({"district_id": matrix.index,
                         "corrected_p_value": [result.p for result in corrected],
                         "slope_without_gap_months": gap_free["sen_slope_mm_per_year"]})


# --- Rainfall deficit ---

def rainfall_deficit_rows(rainfall):
    """Take the rainfall table; return per district the latest 12-month total and its percentile in its own history.

    The history is the same 12-month window in every year of the record, including the latest. A low
    percentile means a dry year for that district. Part 6 turns these into scores.
    """
    totals = twelve_month_totals(rainfall)
    latest = totals.iloc[:, -1]
    if latest.isna().any():
        incomplete = latest[latest.isna()].index.tolist()
        raise clean.DataValidationError(f"The newest 12 months are incomplete for district_id: {incomplete}")
    return pd.DataFrame({
        "district_id": totals.index,
        "latest_12_month_mm": latest.to_numpy(),
        "average_12_month_mm": totals.mean(axis=1).to_numpy(),
        "windows_compared": totals.notna().sum(axis=1).to_numpy(),
        "percentile": [stats.percentileofscore(totals.loc[district_id].dropna(), latest[district_id], kind="mean")
                       for district_id in totals.index],
    })


# --- Evidence test ---

def district_latitudes(district_rows):
    """Take the rows from clean.build_district_rows; return the latitude of each district's centre, by district_id."""
    return pd.Series({row["district_id"]: wkt.loads(row["geometry_wkt"]).centroid.y for row in district_rows})


def evidence_inputs(trends, demand_rows, latitudes):
    """Take the trend rows, demand rows and latitudes; return one row per district with the values the tests compare."""
    inputs = trends.pivot(index="district_id", columns="variable", values="sen_slope_mm_per_year")
    inputs = inputs.join(demand_rows.set_index("district_id")[["tubewells_per_100_km2", "pop_density_per_km2"]])
    inputs["latitude"] = latitudes
    inputs["district"] = inputs.index.map(DISTRICT_BY_ID)
    inputs["boundary_mismatch"] = inputs["district"].isin(config.BOUNDARY_MISMATCH_DISTRICTS)
    return inputs


def spearman_row(test_name, first, second, excludes_boundary_mismatch=False):
    """Take a test's name and two lists of district values; return that test's row for the database."""
    result = stats.spearmanr(first, second)
    return {"test_name": test_name, "n_districts": len(first), "spearman_rho": float(result.statistic),
            "p_value": float(result.pvalue), "excludes_boundary_mismatch": excludes_boundary_mismatch}


def holding_fixed_row(test_name, main_test, first_with_third, second_with_third):
    """Take the row linking two values and each one's row with a third; return their link with the third held fixed.

    This is the standard partial-correlation formula. It asks whether two values still go together
    among districts that are alike in the third value.
    """
    rho_main = main_test["spearman_rho"]
    rho_first = first_with_third["spearman_rho"]
    rho_second = second_with_third["spearman_rho"]
    rho = (rho_main - rho_first * rho_second) / math.sqrt((1 - rho_first ** 2) * (1 - rho_second ** 2))
    degrees_of_freedom = main_test["n_districts"] - 3  # One fewer than a plain correlation, for the value held fixed
    t_value = rho * math.sqrt(degrees_of_freedom / (1 - rho ** 2))
    return {"test_name": test_name, "n_districts": main_test["n_districts"], "spearman_rho": rho,
            "p_value": float(2 * stats.t.sf(abs(t_value), degrees_of_freedom)), "excludes_boundary_mismatch": False}


def build_evidence_rows(trends, demand_rows, latitudes):
    """Take the trend rows, demand rows and latitudes; return one row per test, sorted, ready for the database."""
    inputs = evidence_inputs(trends, demand_rows, latitudes)
    slope = inputs[config.VARIABLE_GROUNDWATER]
    tubewells = inputs["tubewells_per_100_km2"]
    agreeing = inputs[~inputs["boundary_mismatch"]]
    tubewell_test = spearman_row(config.TEST_TUBEWELLS, slope, tubewells)
    slope_latitude = spearman_row(config.TEST_SLOPE_LATITUDE, slope, inputs["latitude"])
    tubewells_latitude = spearman_row(config.TEST_TUBEWELLS_LATITUDE, tubewells, inputs["latitude"])
    rows = pd.DataFrame([
        tubewell_test,
        spearman_row(config.TEST_TUBEWELLS, agreeing[config.VARIABLE_GROUNDWATER], agreeing["tubewells_per_100_km2"],
                     excludes_boundary_mismatch=True),
        spearman_row(config.TEST_POPULATION, slope, inputs["pop_density_per_km2"]),
        spearman_row(config.TEST_RAINFALL_ANNUAL, slope, inputs[config.VARIABLE_RAINFALL_ANNUAL]),
        spearman_row(config.TEST_RAINFALL_MONTHLY, slope, inputs[config.VARIABLE_RAINFALL_MONTHLY]),
        slope_latitude,
        tubewells_latitude,
        holding_fixed_row(config.TEST_TUBEWELLS_HOLDING_LATITUDE, tubewell_test, slope_latitude, tubewells_latitude),
    ])
    return rows.sort_values(["test_name", "excludes_boundary_mismatch"], ignore_index=True)[EVIDENCE_COLUMNS]


def evidence_row(evidence, test_name, excludes_boundary_mismatch=False):
    """Take the evidence rows; return one test's row."""
    return evidence[(evidence["test_name"] == test_name)
                    & (evidence["excludes_boundary_mismatch"] == excludes_boundary_mismatch)].iloc[0]


def is_significant(row):
    """Take a test's row; return True if its p-value is below the significance level."""
    return bool(row["p_value"] < config.SIGNIFICANCE_LEVEL)


def over_extraction_wording_allowed(evidence):
    """Take the evidence rows; return True only if the rule in CLAUDE.md allows the over-extraction sentence.

    Test 1 must be significant and test 3 (whole-year rainfall) must not be. Test 1 must also be negative:
    "losing groundwater faster" means a more negative slope, so a significant positive result would make the
    sentence false.
    """
    tubewells = evidence_row(evidence, config.TEST_TUBEWELLS)
    rainfall = evidence_row(evidence, config.TEST_RAINFALL_ANNUAL)
    return is_significant(tubewells) and bool(tubewells["spearman_rho"] < 0) and not is_significant(rainfall)


def evidence_conclusion(evidence):
    """Take the evidence rows; return the one conclusion the numbers allow."""
    tubewells = evidence_row(evidence, config.TEST_TUBEWELLS)
    if over_extraction_wording_allowed(evidence):
        return config.OVER_EXTRACTION_SENTENCE
    if not is_significant(tubewells):
        return ("Tubewell density shows no significant link with groundwater trends, so this test gives no support "
                "for extraction as an explanation.")
    if tubewells["spearman_rho"] > 0:
        return ("Districts with more tubewells tend to be losing groundwater more slowly, not faster, so this test "
                "gives no support for extraction as an explanation.")
    return ("Districts with more tubewells tend to be losing groundwater faster, but whole-year rainfall shows a "
            "matching pattern as well. The project's rule (CLAUDE.md section 3) therefore does not allow this result "
            "to be presented as evidence of extraction alone. Both links are reported, and this test cannot single "
            "out either.")


def geography_conclusion(evidence):
    """Take the evidence rows; return what the geography check means for test 1."""
    if not is_significant(evidence_row(evidence, config.TEST_TUBEWELLS)):
        return "Test 1 is not significant, so there is no tubewell link for geography to explain."
    if is_significant(evidence_row(evidence, config.TEST_TUBEWELLS_HOLDING_LATITUDE)):
        return "The tubewell link remains significant among districts at similar north-south positions."
    return ("The tubewell link is no longer significant among districts at similar north-south positions. Tubewells "
            "and groundwater trends both follow a north-south pattern, so this test cannot tell a tubewell effect "
            "from any other difference between north and south. It does not show that tubewells have no effect.")


# --- Report ---

def format_p(p_value):
    """Take a p-value; return it as report text. Very small values are shown as a limit, never as zero."""
    return "<0.001" if p_value < 0.001 else f"{p_value:.3f}"


def correlation_size(rho):
    """Take a correlation; return its size word, whichever its sign."""
    if abs(rho) >= config.STRONG_CORRELATION:
        return "Strong"
    return "Moderate" if abs(rho) >= config.MODERATE_CORRELATION else "Weak"


def describe_test(row):
    """Take a test's row; return its size, direction and significance in words."""
    direction = "negative" if row["spearman_rho"] < 0 else "positive"
    significance = "significant" if is_significant(row) else "not significant"
    return f"{correlation_size(row['spearman_rho'])} {direction}, {significance}"


def chart_statistics(row):
    """Take a test's row; return its numbers as one line of text, for a chart's subtitle."""
    shown_p = format_p(row["p_value"])
    p_text = f"p {shown_p[0]} {shown_p[1:]}" if shown_p.startswith("<") else f"p = {shown_p}"
    return (f"Spearman rho = {row['spearman_rho']:+.2f}, {p_text}, n = {row['n_districts']}: "
            f"{describe_test(row).lower()}")


def evidence_table_row(label, row):
    """Take a label and a test's row; return one row of a report table."""
    return (f"| {label} | {row['spearman_rho']:+.3f} | {format_p(row['p_value'])} | {row['n_districts']} | "
            f"{describe_test(row)} |")


def plain_reading(row, measure):
    """Take a test's row and the name of what it compares; return one plain sentence on what the test shows."""
    if not is_significant(row):
        return f"No significant link between {measure} and groundwater trends."
    direction = "more negative" if row["spearman_rho"] < 0 else "less negative"
    return f"Districts with higher {measure} tend to have {direction} groundwater trends."


def count_trends(trends, variable):
    """Take the trend rows and a variable; return how many districts fall, rise and show neither."""
    counts = trends.loc[trends["variable"] == variable, "trend"].value_counts()
    return {label: int(counts.get(label, 0)) for label in ("decreasing", "increasing", "no trend")}


def report_facts(groundwater, rainfall):
    """Take the two monthly tables; return the context figures the report quotes."""
    pairs = monthly_matrix(groundwater, "gws_mm").T.corr().stack()
    different_districts = pairs.index.get_level_values(0) != pairs.index.get_level_values(1)
    calendar_month = pd.to_datetime(rainfall["month"]).dt.month.rename("calendar_month")
    mean_by_month = rainfall.groupby(["district_id", calendar_month])["rain_mm"].mean().unstack()
    wettest_share = mean_by_month.apply(lambda row: row.nlargest(config.WETTEST_MONTHS).sum() / row.sum(), axis=1)
    rain = monthly_matrix(rainfall, "rain_mm")
    totals = twelve_month_totals(rainfall)
    newest_flags = set(pd.concat([table.loc[table["month"] == table["month"].max(), "quality_flag"]
                                  for table in (groundwater, rainfall)])) - {config.FLAG_OK}
    return {
        "newest_month_flag": ", ".join(sorted(newest_flags)) or config.FLAG_OK,
        "record_years": rain.shape[1] / config.MONTHS_PER_YEAR,
        "median_district_correlation": pairs[different_districts].median(),
        "wettest_months_share_percent": wettest_share.median() * 100,
        "newest_month": str(rain.columns[-1]),
        "newest_month_share_percent": (rain.iloc[:, -1] / totals.iloc[:, -1]).median() * 100,
        "newest_window": f"{rain.columns[-config.MONTHS_PER_YEAR]} to {rain.columns[-1]}",
    }


def newest_month_line(facts):
    """Take the report facts; return the limitation line on the newest month, whose completeness v2 files cannot prove."""
    if facts["newest_month_flag"] == config.FLAG_OK:
        return f"- **Newest month.** {facts['newest_month']} is complete by its counts of daily images and pentads."
    return (f"- **Newest month.** {facts['newest_month']} is flagged `{facts['newest_month_flag']}` and is included. "
            f"In a typical district it holds {facts['newest_month_share_percent']:.1f}% of the latest 12-month rain, "
            "so an incomplete month would change the deficit little.")


def groundwater_summary(trends, checks, groundwater, facts):
    """Take the groundwater results; return the plain summary lines for the report."""
    rows = trends[trends["variable"] == config.VARIABLE_GROUNDWATER].merge(checks, on="district_id")
    counts = count_trends(trends, config.VARIABLE_GROUNDWATER)
    still_significant = rows[rows["corrected_p_value"] < config.SIGNIFICANCE_LEVEL]
    still_falling = int((still_significant["sen_slope_mm_per_year"] < 0).sum())
    still_rising = int((still_significant["sen_slope_mm_per_year"] > 0).sum())
    fastest = rows.nsmallest(1, "sen_slope_mm_per_year").iloc[0]
    fastest_values = groundwater.loc[groundwater["district_id"] == fastest["district_id"], "gws_mm"]
    largest_gap_change = (rows["sen_slope_mm_per_year"] - rows["slope_without_gap_months"]).abs().max()
    return [
        f"- **Groundwater, Seasonal Mann-Kendall test:** {counts['decreasing']} districts show a significant fall, "
        f"{counts['increasing']} a significant rise and {counts['no trend']} no significant trend.",
        f"- **Groundwater, after correcting for neighbouring months being alike:** {still_falling} significant falls "
        f"and {still_rising} significant rises remain. The plain test is overconfident, so these lower counts are the "
        "safer reading.",
        f"- **Size:** the middle district's slope is {rows['sen_slope_mm_per_year'].median():+.3f} mm/year. The "
        f"fastest fall is {DISTRICT_BY_ID[fastest['district_id']]} at {fastest['sen_slope_mm_per_year']:+.3f} mm/year, "
        f"about {fastest['sen_slope_mm_per_year'] * facts['record_years']:+.0f} mm over {facts['record_years']:.1f} "
        f"years. Over the same period its storage ranged from {fastest_values.min():.0f} to "
        f"{fastest_values.max():.0f} mm.",
        f"- **GRACE gap months:** leaving them out changes no district's slope by more than {largest_gap_change:.3f} "
        "mm/year.",
    ]


def rainfall_summary(trends, deficit, facts):
    """Take the rainfall results; return the plain summary lines for the report."""
    annual = count_trends(trends, config.VARIABLE_RAINFALL_ANNUAL)
    monthly = count_trends(trends, config.VARIABLE_RAINFALL_MONTHLY)
    driest = deficit.nsmallest(1, "percentile").iloc[0]
    wettest = deficit.nlargest(1, "percentile").iloc[0]
    below_middle = int((deficit["percentile"] < 50).sum())
    return [
        f"- **Rainfall, whole-year totals:** {annual['decreasing']} districts show a significant fall, "
        f"{annual['increasing']} a significant rise and {annual['no trend']} no significant trend.",
        f"- **Rainfall, monthly slope:** {monthly['decreasing']} significant falls, {monthly['increasing']} "
        f"significant rises and {monthly['no trend']} no significant trend.",
        f"- **Rainfall deficit, {facts['newest_window']}:** the driest district against its own history is "
        f"{DISTRICT_BY_ID[driest['district_id']]} (percentile {driest['percentile']:.1f}) and the wettest is "
        f"{DISTRICT_BY_ID[wettest['district_id']]} (percentile {wettest['percentile']:.1f}). {below_middle} of "
        f"{len(deficit)} districts are below the middle of their own record.",
    ]


def groundwater_table(trends, checks):
    """Take the groundwater results; return report table rows, fastest fall first."""
    rows = trends[trends["variable"] == config.VARIABLE_GROUNDWATER].merge(checks, on="district_id")
    lines = []
    for row in rows.sort_values("sen_slope_mm_per_year").itertuples():
        district = DISTRICT_BY_ID[row.district_id]
        marker = " †" if district in config.BOUNDARY_MISMATCH_DISTRICTS else ""
        lines.append(f"| {district}{marker} | {row.sen_slope_mm_per_year:+.3f} | {format_p(row.mk_p_value)} | "
                     f"{row.trend} | {format_p(row.corrected_p_value)} | {row.slope_without_gap_months:+.3f} |")
    return lines


def rainfall_table(trends):
    """Take the trend rows; return report table rows for both rainfall measures, lowest whole-year slope first."""
    annual = trends[trends["variable"] == config.VARIABLE_RAINFALL_ANNUAL]
    monthly = trends[trends["variable"] == config.VARIABLE_RAINFALL_MONTHLY]
    rows = annual.merge(monthly, on="district_id", suffixes=("_annual", "_monthly"))
    return [f"| {DISTRICT_BY_ID[row.district_id]} | {row.sen_slope_mm_per_year_annual:+.2f} | "
            f"{format_p(row.mk_p_value_annual)} | {row.trend_annual} | {row.sen_slope_mm_per_year_monthly:+.3f} | "
            f"{format_p(row.mk_p_value_monthly)} | {row.trend_monthly} |"
            for row in rows.sort_values("sen_slope_mm_per_year_annual").itertuples()]


def deficit_table(deficit):
    """Take the rainfall deficit rows; return report table rows, driest first."""
    return [f"| {DISTRICT_BY_ID[row.district_id]} | {row.latest_12_month_mm:.1f} | {row.average_12_month_mm:.1f} | "
            f"{row.percentile:.1f} |" for row in deficit.sort_values("percentile").itertuples()]


def build_report(trends, checks, deficit, evidence, facts, groundwater_lines, rainfall_lines):
    """Take every result; return the trend report as Markdown text."""
    tubewells = evidence_row(evidence, config.TEST_TUBEWELLS)
    population = evidence_row(evidence, config.TEST_POPULATION)
    rainfall_annual = evidence_row(evidence, config.TEST_RAINFALL_ANNUAL)
    rainfall_monthly = evidence_row(evidence, config.TEST_RAINFALL_MONTHLY)
    charts = {chart["test"]: f"![{chart['title']}](../figures/{chart['file']})" for chart in EVIDENCE_CHARTS}
    windows = int(deficit["windows_compared"].max())
    return "\n".join([
        "# Part 04 — Trends, rainfall deficit and evidence test",
        "",
        "Generated by `python -m core.analysis`. The tables and conclusions come from the data each time it runs. "
        "Groundwater values are stored water in mm, not depth to the water table. Every value is an average over a "
        "whole district at about 28 km resolution, not a single-well measurement.",
        "",
        "## Summary",
        "",
        *groundwater_lines,
        *rainfall_lines,
        f"- **Evidence test:** {evidence_conclusion(evidence)}",
        f"- **Geography check:** {geography_conclusion(evidence)}",
        "",
        "## What the words mean",
        "",
        "- **Sen's slope:** the typical change per year, taken as the middle value of many pairwise comparisons, so "
        "one unusual year cannot distort it.",
        "- **Mann-Kendall test:** checks whether a series really rises or falls rather than only varying. The seasonal "
        "version compares each calendar month only with the same month in other years.",
        f"- **Significant:** a p-value below {config.SIGNIFICANCE_LEVEL}, meaning a pattern this strong would rarely "
        "appear by chance alone. It does not say why the pattern exists.",
        "- **Spearman rho:** a number from -1 to +1 showing whether two values put the districts in the same order. "
        f"Size words used here: below {config.MODERATE_CORRELATION} weak, from {config.MODERATE_CORRELATION} moderate, "
        f"from {config.STRONG_CORRELATION} strong.",
        "",
        "## Groundwater trends",
        "",
        "Seasonal Mann-Kendall test and Sen's slope, using all months of the record.",
        "",
        "| District | Sen's slope (mm/year) | p-value | Trend | Corrected p-value | "
        "Slope without GRACE gap months (mm/year) |",
        "|---|---:|---:|---|---:|---:|",
        *groundwater_table(trends, checks),
        "",
        "† Map and PBS areas differ by more than 20% (CLAUDE.md section 3).",
        "",
        "The plain test treats the 12 calendar months as separate pieces of evidence, but groundwater storage changes "
        "slowly, so neighbouring months are nearly the same measurement. The corrected test (the library's correlated "
        "seasonal test, following Hirsch and Slack) allows for this. It uses whole years only, so it leaves out the "
        "newest part-year. The exact count depends a little on which month is taken as the start of the year: a "
        "one-off check on the data to 2026-05 found 9 to 12 falls and 0 to 1 rises across the 12 possible starts. The "
        "slope column is the same for both tests. The risk index in Part 6 uses the slope, not the p-value.",
        "",
        "## Rainfall trends",
        "",
        "| District | Whole-year slope (mm/year) | p-value | Trend | Monthly slope (mm/year) | p-value | Trend |",
        "|---|---:|---:|---|---:|---:|---|",
        *rainfall_table(trends),
        "",
        "The two slopes measure different things. The whole-year slope is how many mm the 12-month total "
        f"({facts['newest_window']} and the same window in earlier years) changes each year, so it counts every "
        "millimetre. The monthly slope uses groundwater's method: how many mm a typical month's total changes each "
        "year, taken as the middle value across all calendar months, most of them dry. In a typical district "
        f"{facts['wettest_months_share_percent']:.0f}% of the rain falls in its {config.WETTEST_MONTHS} wettest "
        "months, which that middle value barely reflects.",
        "",
        "## Rainfall deficit",
        "",
        f"The latest 12-month total ({facts['newest_window']}) against the same window in each of the {windows} years "
        "of the record, including the latest. A low percentile means a dry year for that district. The percentile uses "
        '`scipy.stats.percentileofscore(history, value, kind="mean")`. Part 6 turns these into scores.',
        "",
        "| District | Latest 12 months (mm) | Average of all windows (mm) | Percentile in its own history |",
        "|---|---:|---:|---:|",
        *deficit_table(deficit),
        "",
        "## Evidence test",
        "",
        "Spearman rank correlation across the districts, between each district's groundwater Sen's slope and:",
        "",
        "| Test | rho | p-value | Districts | Result |",
        "|---|---:|---:|---:|---|",
        evidence_table_row("1. Tubewells per 100 km²", tubewells),
        evidence_table_row("1. Tubewells per 100 km², without the 8 boundary-mismatch districts",
                       evidence_row(evidence, config.TEST_TUBEWELLS, excludes_boundary_mismatch=True)),
        evidence_table_row("2. Population per km²", population),
        evidence_table_row("3. Rainfall slope, whole-year totals (decides test 3)", rainfall_annual),
        evidence_table_row("3. Rainfall slope, monthly (shown for comparison)", rainfall_monthly),
        "",
        "A negative rho with tubewells or population means districts with more of them have more negative groundwater "
        "trends. A positive rho with rainfall means districts with a more positive rainfall slope have a more positive "
        "groundwater slope.",
        "",
        "**What each test shows:**",
        "",
        f"- Test 1: {plain_reading(tubewells, 'tubewell density')}",
        f"- Test 2: {plain_reading(population, 'population density')}",
        f"- Test 3, whole-year totals: {plain_reading(rainfall_annual, 'rainfall slopes')}",
        f"- Test 3, monthly slope: {plain_reading(rainfall_monthly, 'rainfall slopes')}",
        "",
        f"**Conclusion:** {evidence_conclusion(evidence)}",
        "",
        "Which rainfall measure decides test 3 was chosen after both results had been seen, so both are reported here. "
        "Test 1 is correlation across districts: it cannot show that one thing is the reason for another.",
        "",
        charts[config.TEST_TUBEWELLS],
        "",
        charts[config.TEST_POPULATION],
        "",
        charts[config.TEST_RAINFALL_ANNUAL],
        "",
        charts[config.TEST_RAINFALL_MONTHLY],
        "",
        "## Geography check",
        "",
        "This check goes beyond the three tests in CLAUDE.md. It asks whether districts' north-south position could "
        "account for test 1.",
        "",
        "| Check | rho | p-value | Districts | Result |",
        "|---|---:|---:|---:|---|",
        evidence_table_row("Groundwater trend against latitude", evidence_row(evidence, config.TEST_SLOPE_LATITUDE)),
        evidence_table_row("Tubewells per 100 km² against latitude",
                           evidence_row(evidence, config.TEST_TUBEWELLS_LATITUDE)),
        evidence_table_row("Groundwater trend against tubewells, latitude held fixed",
                       evidence_row(evidence, config.TEST_TUBEWELLS_HOLDING_LATITUDE)),
        "",
        geography_conclusion(evidence),
        "",
        charts[config.TEST_SLOPE_LATITUDE],
        "",
        "## Limitations",
        "",
        "- **The groundwater model has no pumping in it.** The model behind these values (CLSM) has no scheme for "
        'groundwater withdrawal, and Li and others (2019) report that assimilating GRACE "fails to compensate for the '
        'lack of a groundwater withdrawal scheme" where abstraction is intensive. Local pumping may therefore be '
        "under-represented, so a result here, strong or weak, is not a direct measure of pumping.",
        "- **Rainfall is already inside the groundwater values.** The model is driven by weather analysis data from "
        "ECMWF, so some link between rainfall and modelled groundwater is built in. This data is not CHIRPS, but it "
        "describes the same weather.",
        f"- **Districts are smaller than GRACE can separate.** GRACE's effective resolution is about 300 km, and its "
        f"series are only meaningful over regions of at least about {config.GRACE_MEANINGFUL_AREA_KM2:,} km² "
        "(Humphrey, Rodell and Eicker, pages 5-6, 9 and 12). The largest district, Chagai, is "
        f"{config.LARGEST_DISTRICT_AREA_KM2:,} km² and the whole province {config.MAP_TOTAL_AREA_KM2:,} km². "
        "Differences between districts therefore rest "
        "heavily on the model rather than on GRACE measuring each district separately.",
        f"- **Districts are not independent.** The typical correlation between two districts' groundwater series is "
        f"{facts['median_district_correlation']:.2f}. The p-values in the evidence test assume independent districts, "
        "so they are likely to look stronger than they should.",
        "- **The plain trend test is overconfident,** as the corrected p-values above show. The `trends` table stores "
        "the plain test, as CLAUDE.md specifies, so later parts must not present its labels without this caveat.",
        "- **Demand data are snapshots** (population 2023, tubewells 2024) compared with trends from 2003 onward. They "
        "cannot show when tubewells were added.",
        "- **Shared and estimated figures.** Lehri and Sibi share one PBS figure, and Sohbatpur's tubewell figure is "
        "an estimate. All 35 districts are included, as CLAUDE.md asks.",
        newest_month_line(facts),
        "- **GRACE gaps.** Months between the two missions are included; the table shows their effect. Shorter missing "
        "months during 2011-2017 are not marked in the data.",
        "",
        "## Sources",
        "",
        "- Li and others (2019), Global GRACE data assimilation for groundwater and drought monitoring: advances and "
        "challenges, Water Resources Research 55(9), 7564-7586: https://doi.org/10.1029/2018WR024618",
        "- GLDAS-2.2 dataset description (model, ECMWF forcing, GRACE assimilation): "
        "https://developers.google.com/earth-engine/datasets/catalog/NASA_GLDAS_V022_CLSM_G025_DA1D",
        "- Humphrey, Rodell and Eicker, Using satellite-based terrestrial water storage data: a review (preprint): "
        "https://ntrs.nasa.gov/api/citations/20230001360/downloads/Rodell-Humphrey22_preprint2.pdf",
        "- Hirsch and Slack (1984), A nonparametric trend test for seasonal data with serial dependence, Water "
        "Resources Research 20(6), 727-732: https://doi.org/10.1029/WR020i006p00727",
        "",
        f"Data source: {config.SOURCE_LINE.removeprefix('Source: ')}.",
        "",
    ])


def save_evidence_charts(inputs, evidence, figures_dir):
    """Take the district values and the test results; save one chart per test into figures_dir."""
    for chart in EVIDENCE_CHARTS:
        statistics = chart_statistics(evidence_row(evidence, chart["test"]))
        if chart["test"] == config.TEST_TUBEWELLS:
            without = evidence_row(evidence, chart["test"], excludes_boundary_mismatch=True)
            statistics += f"\nWithout the square districts: {chart_statistics(without)}"
        figure = plots.district_scatter(inputs, chart["x"], chart["title"], chart["x_label"], statistics,
                                        chart["log_x"])
        plots.save_chart(figure, Path(figures_dir) / chart["file"])


# --- Run everything ---

def run_analysis(combined_csv=config.COMBINED_CSV, demand_csv=config.DEMAND_CSV,
                 districts_geojson=config.DISTRICTS_GEOJSON, report_path=config.TREND_REPORT,
                 figures_dir=config.FIGURES_DIR):
    """Calculate everything from the project's files, then write the trend report and charts. Returns the report."""
    groundwater, rainfall = clean.split_combined(combined_csv)
    demand_rows = clean.build_demand_rows(demand_csv)
    latitudes = district_latitudes(clean.build_district_rows(districts_geojson))

    trends = build_trend_rows(groundwater, rainfall)
    evidence = build_evidence_rows(trends, demand_rows, latitudes)
    checks = groundwater_checks(groundwater)
    deficit = rainfall_deficit_rows(rainfall)
    facts = report_facts(groundwater, rainfall)

    save_evidence_charts(evidence_inputs(trends, demand_rows, latitudes), evidence, figures_dir)
    report = build_report(trends, checks, deficit, evidence, facts,
                          groundwater_summary(trends, checks, groundwater, facts),
                          rainfall_summary(trends, deficit, facts))
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    # A fixed line ending gives byte-identical output on every computer.
    Path(report_path).write_text(report, encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    run_analysis()
    logger.info("Wrote the report to %s", config.TREND_REPORT)
    logger.info("Wrote the charts to %s", config.FIGURES_DIR)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

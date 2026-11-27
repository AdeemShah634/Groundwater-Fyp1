"""Tests for core/stress.py. No database is needed here.

The expected numbers are worked out by hand, or by plain Python that shares no code with core/stress.py.
"""

import csv
import datetime
import re
from collections import defaultdict

import pandas as pd
import pytest

from core import clean, config, plots, stress

# Four years from January 2003: the Januaries hold 10, 20, 30 and 40 mm and every other month 25 mm
FOUR_YEARS = [value for year in range(1, 5) for value in [10 * year] + [25] * 11]


def groundwater_table(values, first_month="2003-01", district_id=1):
    """Make a one-district groundwater table, shaped like the one clean.split_combined returns."""
    months = pd.period_range(first_month, periods=len(values), freq="M")
    return pd.DataFrame({"district_id": district_id, "month": [month.to_timestamp().date() for month in months],
                         "gws_mm": [float(value) for value in values]})


def forecast_rows(months_and_values, model=config.MODEL_SHOWN, district_id=1):
    """Make one district's forecast rows from ('YYYY-MM', value) pairs, shaped like clean.build_forecast_rows."""
    return pd.DataFrame({"district_id": district_id, "model": model,
                         "month": [pd.Period(month, "M").to_timestamp().date() for month, _ in months_and_values],
                         "yhat_mm": [float(value) for _, value in months_and_values]})


def first_day(month):
    """Take 'YYYY-MM'; return the date the project stores for that month."""
    return pd.Period(month, "M").to_timestamp().date()


# --- The bands ---

@pytest.mark.parametrize("percentile, level", [
    (0, "Severe"), (9.99, "Severe"), (10, "Critical"), (19.99, "Critical"), (20, "Moderate"), (30, "Moderate"),
    (30.01, "Stable"), (100, "Stable")])
def test_stress_levels_follow_the_bands_in_claude_md_exactly(percentile, level):
    assert stress.stress_levels(pd.Series([percentile])).iloc[0] == level


def test_stress_colours_and_order_are_the_ones_in_claude_md():
    assert config.STRESS_LEVELS == ("Severe", "Critical", "Moderate", "Stable")
    assert config.STRESS_COLOURS == {"Severe": "#8B4513", "Critical": "#D7301F", "Moderate": "#FEC44F",
                                     "Stable": "#31A354"}


# --- Percentiles ---

def test_a_month_is_ranked_only_among_the_same_calendar_month():
    groundwater = groundwater_table(FOUR_YEARS)
    percentiles = stress.percentiles_in_own_history(groundwater["gws_mm"], groundwater["district_id"],
                                                    groundwater["month"], groundwater)
    # January 2005 holds 30: two Januaries lie below it and three at or below it, so (2/4 + 3/4) / 2 = 62.5%.
    # Had the 25s of the other months been counted, the answer would differ.
    assert percentiles.iloc[24] == 62.5
    # The four Februaries are all 25: none below, all four at or below, so (0 + 4/4) / 2 = 50%
    assert percentiles.iloc[1] == 50


def test_forecast_months_are_compared_with_the_real_record_only():
    rows = stress.build_stress_rows(groundwater_table(FOUR_YEARS), forecast_rows([("2007-01", 35), ("2008-01", 5)]))
    rows = rows.set_index("month")
    # 35 lies above three of the four real Januaries: 75%. Counting the other forecast (5) as history would give 80%.
    assert rows.loc[first_day("2007-01"), "percentile"] == 75
    assert rows.loc[first_day("2008-01"), "percentile"] == 0
    assert rows.loc[first_day("2005-01"), "percentile"] == 62.5  # Real months are not moved by the forecasts


def test_a_forecast_under_every_real_value_is_severe_and_on_the_floor():
    rows = stress.build_stress_rows(groundwater_table(FOUR_YEARS), forecast_rows([("2008-01", 5)]))
    forecast = rows[rows["is_forecast"]].iloc[0]
    assert forecast["stress_level"] == "Severe"
    assert forecast["on_floor"]


def test_only_the_model_shown_is_rated_and_its_value_is_kept():
    other = next(model for model in config.FORECAST_MODELS if model != config.MODEL_SHOWN)
    forecasts = pd.concat([forecast_rows([("2007-01", 35)]),
                           forecast_rows([("2007-01", 12), ("2007-02", 30)], model=other)], ignore_index=True)
    rows = stress.build_stress_rows(groundwater_table(FOUR_YEARS), forecasts)
    rated = rows[rows["is_forecast"]]
    assert rated["month"].tolist() == [first_day("2007-01")]
    assert rated["value_mm"].tolist() == [35]


def test_an_empty_groundwater_value_stops_the_run():
    groundwater = groundwater_table(FOUR_YEARS)
    groundwater.loc[5, "gws_mm"] = float("nan")
    with pytest.raises(clean.DataValidationError, match="empty"):
        stress.build_stress_rows(groundwater, forecast_rows([("2007-01", 35)]))


# --- The floor ---

def test_on_floor_means_within_the_margin_of_the_lowest_real_value_or_under_it():
    assert config.FLOOR_MARGIN_MM == 0.5  # The margin approved for the flag, 16 November 2026
    values = pd.Series([100.0, 100.5, 100.51, 99.0])
    flags = stress.on_floor(values, pd.Series([1, 1, 1, 1]), pd.Series({1: 100.0}))
    assert flags.tolist() == [True, True, False, True]


def test_the_lowest_value_is_taken_per_district():
    groundwater = pd.concat([groundwater_table([5, 3, 9], district_id=1), groundwater_table([7, 8, 6], district_id=2)])
    assert stress.lowest_values(groundwater).to_dict() == {1: 3.0, 2: 6.0}


# --- The real data ---

@pytest.fixture(scope="module")
def real_rows():
    """Return the stress rows made from the project's real files."""
    groundwater, _ = clean.split_combined()
    return stress.build_stress_rows(groundwater, clean.build_forecast_rows())


def test_every_real_month_and_every_forecast_month_of_the_model_shown_is_rated(real_rows):
    assert len(real_rows) == 35 * len(clean.expected_months()) + 35 * 60
    assert real_rows["is_forecast"].sum() == 35 * 60
    assert not real_rows.duplicated(["district_id", "month"]).any()
    assert set(real_rows["stress_level"]) == set(config.STRESS_LEVELS)


def test_real_percentiles_match_a_count_by_hand(real_rows):
    history = defaultdict(list)
    with open(config.COMBINED_CSV, encoding="utf-8", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            history[(int(row["district_id"]), int(row["month"][5:]))].append(float(row["gws_mm"]))
    for row in real_rows.itertuples():
        values = history[(row.district_id, row.month.month)]
        below = sum(value < row.value_mm for value in values)
        at_or_below = sum(value <= row.value_mm for value in values)
        assert row.percentile == pytest.approx((below + at_or_below) / 2 / len(values) * 100)


def test_forecast_months_carry_the_forecast_of_the_model_shown(real_rows):
    forecasts = clean.build_forecast_rows()
    shown = forecasts[forecasts["model"] == config.MODEL_SHOWN].sort_values(["district_id", "month"])
    rated = real_rows[real_rows["is_forecast"]]
    assert rated["value_mm"].tolist() == shown["yhat_mm"].tolist()
    assert rated["month"].tolist() == shown["month"].tolist()
    assert min(rated["month"]) == (pd.Period(config.LAST_MONTH, "M") + 1).to_timestamp().date()


def test_every_forecast_under_the_floor_is_severe_and_flagged_on_the_floor(real_rows):
    forecasts = clean.build_forecast_rows()
    below = forecasts[(forecasts["model"] == config.MODEL_SHOWN) & forecasts["below_floor"]]
    rated = real_rows.merge(below[["district_id", "month"]], on=["district_id", "month"])
    assert len(rated) == len(below) > 0
    assert (rated["stress_level"] == "Severe").all()
    assert rated["on_floor"].all()


# --- The report and the maps ---

@pytest.fixture(scope="module")
def run_folder(tmp_path_factory):
    """Write the stress report and maps from the real files into a temporary folder; return that folder."""
    folder = tmp_path_factory.mktemp("stress")
    stress.run_stress(report_path=folder / "report.md", figures_dir=folder)
    return folder


@pytest.fixture(scope="module")
def report(run_folder):
    return (run_folder / "report.md").read_text(encoding="utf-8")


def test_saved_report_is_exactly_what_the_code_produces(run_folder):
    assert (run_folder / "report.md").read_bytes() == config.STRESS_REPORT.read_bytes()


def test_report_follows_the_project_wording_rules(report):
    assert "caused by" not in report.lower()
    assert not re.search(r"\bAI\b", report)
    assert "stored water in mm, not depth to the water table" in report
    assert "not a single-well measurement" in report
    assert "NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS" in report


def test_report_states_the_bands_from_the_settings(report):
    for level in config.STRESS_LEVELS:
        assert f"| {level} | {stress.BAND_TEXT[level]} | `{config.STRESS_COLOURS[level]}` |" in report


def test_report_gives_the_newest_month_for_every_district(report):
    for district in config.DISTRICT_NAMES:
        assert f"| {district} |" in report


def test_report_gives_every_horizon_year_and_says_uncertainty_grows(report):
    assert re.findall(r"^\| (\d) \| \w+ \d{4} to \w+ \d{4} \|", report, flags=re.MULTILINE) == ["1", "2", "3", "4", "5"]
    assert "less certain with every year ahead" in report


def test_every_map_in_the_report_is_saved_as_a_png(run_folder, report):
    linked = re.findall(r"!\[[^\]]+\]\(\.\./figures/([^)]+)\)", report)
    assert sorted(linked) == sorted([stress.LATEST_MAP, stress.FORECAST_MAPS])
    for file_name in linked:
        assert (run_folder / file_name).read_bytes()[:4] == b"\x89PNG"


def test_the_two_worst_levels_carry_lines_besides_colour():
    assert config.STRESS_HATCHES[config.STRESS_SEVERE] and config.STRESS_HATCHES[config.STRESS_CRITICAL]
    assert config.STRESS_HATCHES[config.STRESS_SEVERE] != config.STRESS_HATCHES[config.STRESS_CRITICAL]
    assert config.STRESS_HATCHES[config.STRESS_MODERATE] is None and config.STRESS_HATCHES[config.STRESS_STABLE] is None


def test_maps_have_a_title_axis_labels_with_units_and_the_source_line():
    shapes = plots.district_shapes(clean.build_district_rows())
    levels = {district_id: config.STRESS_STABLE for district_id in shapes}
    labels = {level: level for level in config.STRESS_LEVELS}
    nobody = pd.DataFrame({"district": [], "x": [], "y": []})
    figure = plots.stress_map(shapes, levels, [1], nobody, "Title", "Subtitle", "Note", labels, "Floor")
    axes = figure.axes[0]
    assert figure.get_suptitle() == "Title"
    assert "degrees east" in axes.get_xlabel() and "degrees north" in axes.get_ylabel()
    assert config.SOURCE_LINE in figure.get_supxlabel()

    grid = plots.stress_map_grid(shapes, [("Panel", levels, [])] * 6, "Grid title", "Note", labels, "Floor")
    header, body = grid.subfigs
    assert header.get_suptitle() == "Grid title"
    assert config.SOURCE_LINE in body.get_supxlabel()
    assert [axes.get_title(loc="left") for axes in body.axes] == ["Panel"] * 6

"""Tests for core/risk_index.py. No database is needed here.

The expected numbers are worked out by hand, or by plain Python that shares no code with core/risk_index.py.
"""

import datetime
import re
from fractions import Fraction

import pandas as pd
import pytest
from scipy import stats

from core import analysis, clean, config, plots, risk_index


def scores_table(rows):
    """Take {district_id: (depletion, rainfall deficit, extraction)}; return risk rows shaped like build_risk_rows'."""
    scores = pd.DataFrame.from_dict(rows, orient="index", columns=list(config.RISK_COMPONENTS)).rename_axis(
        "district_id")
    scores["composite_score"] = risk_index.composite_scores(scores)
    scores["rank"] = risk_index.ranks(scores["composite_score"])
    return scores.reset_index()


def score_by_hand(values, value):
    """Plain Python percent rank, in exact fractions: (average rank - 1) / (count - 1) x 100, higher value ranks higher."""
    rank = 1 + sum(other < value for other in values) + Fraction(sum(other == value for other in values) - 1, 2)
    return (rank - 1) / (len(values) - 1) * 100


# --- Scores ---

def test_percent_rank_gives_100_to_the_worst_and_0_to_the_best():
    assert risk_index.percent_rank(pd.Series([3.0, 1.0, 2.0])).tolist() == [100, 0, 50]


def test_tied_districts_share_their_average_rank():
    assert risk_index.percent_rank(pd.Series([1.0, 2.0, 2.0, 3.0])).tolist() == [0, 50, 50, 100]


def test_weights_are_equal_and_composite_is_the_plain_average():
    assert set(config.RISK_WEIGHTS.values()) == {1}
    scores = scores_table({1: (90.0, 30.0, 60.0)})
    assert scores["composite_score"].iloc[0] == pytest.approx(60)


def test_rank_1_is_the_highest_composite_and_ties_share_the_better_rank():
    assert risk_index.ranks(pd.Series([40.0, 70.0, 40.0, 10.0])).tolist() == [2, 1, 2, 4]


def test_districts_equal_on_paper_share_a_rank_despite_rounding_error():
    assert 0.1 + 0.2 + 0.3 != 0.3 + 0.2 + 0.1  # Equal on paper, different in the computer's last digit
    rows = scores_table({1: (0.1, 0.2, 0.3), 2: (0.3, 0.2, 0.1)})
    assert rows["rank"].tolist() == [1, 1]


def test_a_district_missing_from_an_input_stops_the_run():
    groundwater, rainfall = clean.split_combined()
    trends = analysis.build_trend_rows(groundwater, rainfall)
    deficit = analysis.rainfall_deficit_rows(rainfall).iloc[1:]
    with pytest.raises(clean.DataValidationError, match="Risk index"):
        risk_index.build_risk_rows(trends, deficit, clean.build_demand_rows(), groundwater["month"].max())


# --- Sensitivity check ---

def test_sensitivity_check_reports_who_joins_and_leaves_the_top(monkeypatch):
    monkeypatch.setattr(config, "RISK_TOP_DISTRICTS", 2)
    # Equal weights: 1 = 33.3, 2 = 30.0, 4 = 23.3, 3 = 20.0, so the top 2 are districts 1 and 2.
    # Extraction doubled: 2 = 32.5, 4 = 30.0, 1 = 25.0, 3 = 20.0, so district 4 joins, 1 leaves and moves 2 places.
    rows = scores_table({1: (100.0, 0.0, 0.0), 2: (0.0, 50.0, 40.0), 3: (20.0, 20.0, 20.0), 4: (10.0, 10.0, 50.0)})
    check = risk_index.sensitivity_check(rows).set_index("doubled")
    assert check.loc[config.RISK_DEPLETION, "stayed_in_top"] == 2
    assert check.loc[config.RISK_RAINFALL_DEFICIT, "stayed_in_top"] == 2
    extraction = check.loc[config.RISK_EXTRACTION]
    assert (extraction["stayed_in_top"], extraction["joined"], extraction["left"]) == (1, [4], [1])
    assert extraction["largest_rank_change"] == 2


# --- The real data ---

@pytest.fixture(scope="module")
def inputs():
    """Return the real trend, rainfall deficit and demand rows, and the newest month."""
    groundwater, rainfall = clean.split_combined()
    return (analysis.build_trend_rows(groundwater, rainfall), analysis.rainfall_deficit_rows(rainfall),
            clean.build_demand_rows(), groundwater["month"].max())


@pytest.fixture(scope="module")
def real_rows(inputs):
    """Return the risk rows made from the project's real files."""
    return risk_index.build_risk_rows(*inputs)


def test_one_row_per_district_as_of_the_newest_month(real_rows):
    assert real_rows["district_id"].tolist() == list(range(1, 36))
    assert set(real_rows["as_of_month"]) == {datetime.date.fromisoformat(config.LAST_MONTH + "-01")}
    assert real_rows["rank"].min() == 1


def test_real_scores_and_ranks_match_a_calculation_by_hand(inputs, real_rows):
    """Exact fractions by hand, so ties are exact: a district's rank is 1 + the number of districts scoring higher."""
    trends, deficit, demand_rows, _ = inputs
    slopes = dict(trends.loc[trends["variable"] == "groundwater", ["district_id", "sen_slope_mm_per_year"]].to_numpy())
    rainfall = dict(deficit[["district_id", "percentile"]].to_numpy())
    tubewells = dict(demand_rows[["district_id", "tubewells_per_100_km2"]].to_numpy())
    people = dict(demand_rows[["district_id", "pop_density_per_km2"]].to_numpy())
    composite = {}
    for row in real_rows.itertuples():
        district_id = row.district_id
        depletion = score_by_hand([-value for value in slopes.values()], -slopes[district_id])
        deficit_score = score_by_hand([-value for value in rainfall.values()], -rainfall[district_id])
        extraction = (score_by_hand(list(tubewells.values()), tubewells[district_id])
                      + score_by_hand(list(people.values()), people[district_id])) / 2
        composite[district_id] = (depletion + deficit_score + extraction) / 3
        assert row.depletion_score == pytest.approx(float(depletion))
        assert row.rainfall_deficit_score == pytest.approx(float(deficit_score))
        assert row.extraction_score == pytest.approx(float(extraction))
        assert row.composite_score == pytest.approx(float(composite[district_id]))
    for row in real_rows.itertuples():
        assert row.rank == 1 + sum(other > composite[row.district_id] for other in composite.values())


def test_scores_point_the_right_way(inputs, real_rows):
    trends, deficit, demand_rows, _ = inputs
    scores = real_rows.set_index("district_id")
    groundwater = trends[trends["variable"] == "groundwater"]
    fastest_fall = groundwater.loc[groundwater["sen_slope_mm_per_year"] == groundwater["sen_slope_mm_per_year"].min(),
                                   "district_id"]
    driest = deficit.loc[deficit["percentile"] == deficit["percentile"].min(), "district_id"]
    # The worst district scores 100; districts tied for worst share their average rank (four in the A4 data)
    for worst, component in ((fastest_fall, config.RISK_DEPLETION), (driest, config.RISK_RAINFALL_DEFICIT)):
        expected = 100 * (1 - (len(worst) - 1) / 2 / (len(scores) - 1))
        assert scores.loc[worst, component].tolist() == pytest.approx([expected] * len(worst))
        assert scores[component].max() == pytest.approx(expected)
    assert scores[list(config.RISK_COMPONENTS)].min().min() >= 0
    assert scores[list(config.RISK_COMPONENTS)].max().max() <= 100


def test_the_ranking_is_the_same_with_another_common_percentile_formula(inputs, real_rows):
    """percentileofscore(kind="mean") gives other numbers but must give exactly the same order of districts."""
    trends, deficit, demand_rows, _ = inputs

    def other_formula(values):
        return values.map(lambda value: stats.percentileofscore(values, value, kind="mean"))

    slope = trends[trends["variable"] == "groundwater"].set_index("district_id")["sen_slope_mm_per_year"]
    demand = demand_rows.set_index("district_id")
    composite = (other_formula(-slope) + other_formula(-deficit.set_index("district_id")["percentile"])
                 + (other_formula(demand["tubewells_per_100_km2"]) + other_formula(demand["pop_density_per_km2"])) / 2)
    ranked = risk_index.ranks(composite.round(config.RISK_SCORE_DECIMALS))
    assert ranked.tolist() == real_rows["rank"].tolist()


# --- The report and the charts ---

@pytest.fixture(scope="module")
def run_folder(tmp_path_factory):
    """Write the risk report and charts from the real files into a temporary folder; return that folder."""
    folder = tmp_path_factory.mktemp("risk")
    risk_index.run_risk_index(report_path=folder / "report.md", figures_dir=folder)
    return folder


@pytest.fixture(scope="module")
def report(run_folder):
    return (run_folder / "report.md").read_text(encoding="utf-8")


def test_saved_report_is_exactly_what_the_code_produces(run_folder):
    assert (run_folder / "report.md").read_bytes() == config.RISK_REPORT.read_bytes()


def test_report_follows_the_project_wording_rules(report):
    assert "caused by" not in report.lower()
    assert not re.search(r"\bAI\b", report)
    assert "stored water in mm, not depth to the water table" in report
    assert "not a single-well measurement" in report
    assert "NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS" in report


def test_report_uses_the_over_extraction_words_only_as_the_rule_allows(inputs, report):
    trends, _, demand_rows, _ = inputs
    evidence = analysis.build_evidence_rows(trends, demand_rows,
                                            analysis.district_latitudes(clean.build_district_rows()))
    allowed = analysis.over_extraction_wording_allowed(evidence)
    assert ("this report does not use them" in report) == (not allowed)
    assert ("the pattern is consistent with over-extraction" in report) == allowed


def test_report_ranks_every_district_exactly_once(report):
    for district in config.DISTRICT_NAMES:
        assert len(re.findall(rf"^\| \d+ \| {district}[†‡§]* \|", report, flags=re.MULTILINE)) == 1


def test_report_marks_the_districts_whose_figures_are_approximate_estimated_or_shared(report):
    for district in config.BOUNDARY_MISMATCH_DISTRICTS:
        assert re.search(rf"\| {district}†", report)
    assert "| Sohbatpur‡ |" in report
    assert "| Lehri§ |" in report and "| Sibi§ |" in report


def test_report_gives_one_sensitivity_row_per_component(report):
    for component in config.RISK_COMPONENTS:
        assert re.search(rf"^\| {config.RISK_COMPONENT_LABELS[component]} \| [12] : [12] : [12] \|", report,
                         flags=re.MULTILINE)


def test_every_chart_in_the_report_is_saved_as_a_png(run_folder, report):
    linked = re.findall(r"!\[[^\]]+\]\(\.\./figures/([^)]+)\)", report)
    assert sorted(linked) == sorted([risk_index.RANKING_CHART, risk_index.RISK_MAP])
    for file_name in linked:
        assert (run_folder / file_name).read_bytes()[:4] == b"\x89PNG"


def test_the_bar_parts_add_up_to_the_composite_score(real_rows):
    parts = risk_index.component_parts(real_rows)
    assert parts.sum(axis=1).to_numpy() == pytest.approx(real_rows["composite_score"].to_numpy())


def test_charts_have_a_title_axis_labels_with_units_and_the_source_line(real_rows):
    table = risk_index.component_parts(real_rows).assign(label=[str(rank) for rank in real_rows["rank"]])
    figure = plots.ranking_bars(table, "Title", "Subtitle", "Note")
    axes = figure.axes[0]
    assert figure.get_suptitle() == "Title"
    assert "0 to 100" in axes.get_xlabel()
    assert config.SOURCE_LINE in figure.get_supxlabel()
    assert [text.get_text() for text in axes.get_legend().get_texts()] == list(config.RISK_COMPONENT_LABELS.values())

    shapes = plots.district_shapes(clean.build_district_rows())
    nobody = pd.DataFrame({"district": [], "x": [], "y": []})
    scores = dict(zip(real_rows["district_id"], real_rows["composite_score"]))
    risk_map = plots.risk_map(shapes, scores, nobody, "Map title", "Subtitle", "Note", "Scale")
    assert risk_map.get_suptitle() == "Map title"
    assert "degrees east" in risk_map.axes[0].get_xlabel()
    assert config.SOURCE_LINE in risk_map.get_supxlabel()

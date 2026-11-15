"""The composite risk index: one score per district, ranking the districts by how urgently their groundwater needs
attention. No database code here.

Run from the project root: python -m core.risk_index
This writes the risk-index report and its charts. python -m core.db stores the index in the database.
"""

import logging
import time
from pathlib import Path

import pandas as pd

from core import analysis, clean, config, plots, stress

logger = logging.getLogger(__name__)

RISK_COLUMNS = ["district_id", "as_of_month", *config.RISK_COMPONENTS, "composite_score", "rank"]
RANKING_CHART = "part-06-risk-ranking.png"
RISK_MAP = "part-06-risk-map.png"
# Marks in the ranking table, and what each one means
MARKS = {
    "boundary": ("†", "map and PBS areas differ by more than 20%, so the per-km² figures are approximate"),
    "estimated": ("‡", "the tubewell figure is an estimate (PBS has none)"),
    "shared": ("§", "PBS counts this district together with another, so both carry the same figures"),
}


# --- Scores ---

def percent_rank(values):
    """Take one value per district, where a higher value is worse; return each district's score from 0 to 100.

    The worst district scores 100 and the best 0: (rank - 1) / (districts - 1) x 100. Tied districts share their
    average rank. Only the order of the values counts, not how far apart they are.
    """
    return (values.rank(method="average") - 1) / (len(values) - 1) * 100


def component_scores(trends, deficit, demand_rows):
    """Take the trend rows, the rainfall deficit rows and the demand rows; return the three scores, one row per district."""
    slope = trends[trends["variable"] == config.VARIABLE_GROUNDWATER].set_index("district_id")["sen_slope_mm_per_year"]
    rainfall_percentile = deficit.set_index("district_id")["percentile"]
    demand = demand_rows.set_index("district_id")
    return pd.DataFrame({
        # A more negative slope is a faster fall and a lower percentile a drier year: both are worse, hence the minus
        config.RISK_DEPLETION: percent_rank(-slope),
        config.RISK_RAINFALL_DEFICIT: percent_rank(-rainfall_percentile),
        # The mean of two percent ranks, as CLAUDE.md defines it. It is not ranked again.
        config.RISK_EXTRACTION: (percent_rank(demand["tubewells_per_100_km2"])
                                 + percent_rank(demand["pop_density_per_km2"])) / 2,
    }).rename_axis("district_id")


def composite_scores(scores, weights=config.RISK_WEIGHTS):
    """Take the three scores per district and a weight for each; return each district's weighted average.

    It is rounded to config.RISK_SCORE_DECIMALS, so districts that are equal on paper stay equal and share a rank.
    """
    weighted = sum(scores[component] * weight for component, weight in weights.items()) / sum(weights.values())
    return weighted.round(config.RISK_SCORE_DECIMALS)


def ranks(composite):
    """Take composite scores; return each district's rank, 1 = most urgent. Tied districts share the better rank."""
    return composite.rank(method="min", ascending=False).astype(int)


def build_risk_rows(trends, deficit, demand_rows, as_of_month):
    """Take the trend, rainfall deficit and demand rows and the newest data month; return one row per district, sorted.

    The rows are ready for the database. A district missing from any input stops the run instead of being scored
    on fewer components.
    """
    scores = component_scores(trends, deficit, demand_rows)
    if scores.isna().any(axis=None) or len(scores) != len(config.DISTRICT_NAMES):
        raise clean.DataValidationError(f"Risk index: {len(scores)} districts, and every one needs all three inputs")
    scores["composite_score"] = composite_scores(scores)
    scores["rank"] = ranks(scores["composite_score"])
    scores["as_of_month"] = as_of_month
    return scores.reset_index().sort_values("district_id", ignore_index=True)[RISK_COLUMNS]


# --- Sensitivity check ---

def sensitivity_check(risk_rows):
    """Take the risk rows; return, for each component weighted double in turn, how much the top districts change.

    The top districts are those ranked config.RISK_TOP_DISTRICTS or better. joined and left hold district_ids.
    """
    scores = risk_rows.set_index("district_id")
    top = set(scores.index[scores["rank"] <= config.RISK_TOP_DISTRICTS])
    results = []
    for component in config.RISK_COMPONENTS:
        changed = ranks(composite_scores(scores, {**config.RISK_WEIGHTS, component: config.SENSITIVITY_WEIGHT}))
        changed_top = set(changed.index[changed <= config.RISK_TOP_DISTRICTS])
        results.append({"doubled": component, "stayed_in_top": len(top & changed_top),
                        "joined": sorted(changed_top - top), "left": sorted(top - changed_top),
                        "largest_rank_change": int((changed - scores["rank"]).abs().max())})
    return pd.DataFrame(results)


# --- What the results show ---

def component_parts(risk_rows):
    """Take the risk rows; return each component's part of the composite score (score x weight / total weight)."""
    total = sum(config.RISK_WEIGHTS.values())
    return pd.DataFrame({component: risk_rows[component] * config.RISK_WEIGHTS[component] / total
                         for component in config.RISK_COMPONENTS})


def score_inputs(trends, deficit, demand_rows):
    """Take the inputs of the index; return the values behind each score, one row per district."""
    slope = trends[trends["variable"] == config.VARIABLE_GROUNDWATER].set_index("district_id")["sen_slope_mm_per_year"]
    values = pd.DataFrame({"slope": slope, "rainfall_percentile": deficit.set_index("district_id")["percentile"]})
    return values.join(demand_rows.set_index("district_id")[[
        "tubewells_per_100_km2", "pop_density_per_km2", "tubewells_estimated", "shares_pbs_figures_with"]])


def district_marks(district_id, inputs):
    """Take a district_id and the score inputs; return the marks that belong after its name."""
    values = inputs.loc[district_id]
    checks = {"boundary": analysis.DISTRICT_BY_ID[district_id] in config.BOUNDARY_MISMATCH_DISTRICTS,
              "estimated": bool(values["tubewells_estimated"]), "shared": pd.notna(values["shares_pbs_figures_with"])}
    return "".join(MARKS[name][0] for name, applies in checks.items() if applies)


def ranked(risk_rows):
    """Take the risk rows; return them most urgent first, tied districts in alphabetical order."""
    return risk_rows.sort_values(["rank", "district_id"], ignore_index=True)


def ranking_table(risk_rows, inputs):
    """Take the risk rows and the score inputs; return report table rows, most urgent first."""
    lines = []
    for row in ranked(risk_rows).itertuples():
        values = inputs.loc[row.district_id]
        lines.append(f"| {row.rank} | {analysis.DISTRICT_BY_ID[row.district_id]}{district_marks(row.district_id, inputs)} "
                     f"| {row.composite_score:.1f} | {row.depletion_score:.1f} | {values['slope']:+.3f} | "
                     f"{row.rainfall_deficit_score:.1f} | {values['rainfall_percentile']:.1f} | "
                     f"{row.extraction_score:.1f} | {values['tubewells_per_100_km2']:.1f} | "
                     f"{values['pop_density_per_km2']:.1f} |")
    return lines


def sensitivity_table(check, top_size):
    """Take the sensitivity check and how many districts are in the top group; return report table rows."""
    lines = []
    for row in check.itertuples():
        weights = " : ".join(str(config.SENSITIVITY_WEIGHT if component == row.doubled else config.RISK_WEIGHTS[component])
                             for component in config.RISK_COMPONENTS)
        lines.append(f"| {config.RISK_COMPONENT_LABELS[row.doubled]} | {weights} | {row.stayed_in_top} of {top_size} | "
                     f"{stress.names(row.joined)} | {stress.names(row.left)} | {row.largest_rank_change} |")
    return lines


def tie_text(risk_rows):
    """Take the risk rows; return the districts that share a rank, in words."""
    groups = risk_rows.groupby("rank")["district_id"].apply(list)
    return "; ".join(f"{stress.names(ids)} (rank {rank})" for rank, ids in groups.items() if len(ids) > 1) or "none"


def extraction_wording(evidence):
    """Take the evidence rows; return what the report may say about extraction, under the rule in CLAUDE.md."""
    if analysis.over_extraction_wording_allowed(evidence):
        return ("Where a fast fall comes with a high extraction score, the pattern is consistent with over-extraction. "
                "The index cannot show what lies behind a fall.")
    return ('Part 4\'s evidence test did not meet the project\'s rule for the words "consistent with over-extraction" '
            "(CLAUDE.md section 3), so this report does not use them. A high extraction score means more tubewells "
            "and people per km², not proof that pumping is behind a fall.")


def build_report(risk_rows, inputs, deficit, evidence):
    """Take the risk rows, the score inputs, the rainfall deficit rows and the evidence rows; return the report."""
    order = ranked(risk_rows)
    top = order[order["rank"] <= config.RISK_TOP_DISTRICTS]
    check = sensitivity_check(risk_rows)
    as_of = stress.month_name(risk_rows["as_of_month"].iloc[0])
    districts = len(risk_rows)
    rainfall_scores = risk_rows[config.RISK_RAINFALL_DEFICIT]
    windows = int(deficit["windows_compared"].max())
    labels = config.RISK_COMPONENT_LABELS
    top_lines = [f"{row.rank}. {analysis.DISTRICT_BY_ID[row.district_id]} ({row.composite_score:.1f})"
                 for row in top.itertuples()]
    return "\n".join([
        "# Part 06 — Composite risk index",
        "",
        "Generated by `python -m core.risk_index`. The tables and numbers come from the data each time it runs. "
        "Groundwater values are stored water in mm, not depth to the water table. Every value is an average over a "
        "whole district at about 28 km resolution, not a single-well measurement.",
        "",
        "## Summary",
        "",
        f"- **Most urgent, as of {as_of}:** " + "; ".join(top_lines) + ". Composite scores run from 0 to 100.",
        f"- **Tied districts share a rank:** {tie_text(risk_rows)}.",
        f"- **Sensitivity check:** with one component weighted double, {check['stayed_in_top'].min()} to "
        f"{check['stayed_in_top'].max()} of the {len(top)} districts ranked {config.RISK_TOP_DISTRICTS} or better stay "
        f"there. The largest move of any district is {check['largest_rank_change'].max()} places.",
        f"- **Extraction:** {extraction_wording(evidence)}",
        "",
        "## How the index is worked out",
        "",
        f"Each component is a percent rank across the {districts} districts: (rank - 1) / ({districts} - 1) x 100. The "
        "worst district scores 100 and the best 0; tied districts share their average rank.",
        "",
        "| Component | Measure | Worse means | From |",
        "|---|---|---|---|",
        f"| {labels[config.RISK_DEPLETION]} | Sen's slope of groundwater storage, Seasonal Mann-Kendall, "
        "whole record (mm/year) | More negative | Part 4 |",
        f"| {labels[config.RISK_RAINFALL_DEFICIT]} | Percentile of the latest 12-month rainfall total in the district's "
        f"own record (the same 12 months in each of {windows} years) | Lower | Part 4 |",
        f"| {labels[config.RISK_EXTRACTION]} | Mean of the percent ranks of tubewells per 100 km² (PBS 2024) and "
        "people per km² (PBS 2023) | Higher | Part 3 |",
        "",
        f"The composite score is the average of the three with equal weights, as CLAUDE.md sets out. Rank 1 is the "
        f"most urgent, and tied districts share the better rank. Composite scores are rounded to "
        f"{config.RISK_SCORE_DECIMALS} decimal places before ranking: districts that are equal on paper can differ in "
        "the computer's last digit, which would otherwise split their tie by chance.",
        "",
        "A percent rank keeps only the order of the districts, not the size of the differences. The ranking is "
        "the same with another common percentile formula (a test checks this); only the numbers shown change.",
        "",
        "## Ranking",
        "",
        "| Rank | District | Composite | Depletion score | Slope (mm/year) | Rainfall deficit score | "
        "Rainfall percentile | Extraction score | Tubewells per 100 km² | People per km² |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        *ranking_table(risk_rows, inputs),
        "",
        *[f"{mark} {meaning}." for mark, meaning in MARKS.values()],
        "",
        f"![Composite risk ranking](../figures/{RANKING_CHART})",
        "",
        f"![Composite risk map](../figures/{RISK_MAP})",
        "",
        "## Sensitivity check",
        "",
        f"Each component in turn is weighted {config.SENSITIVITY_WEIGHT}, the others keeping their weight, and the "
        f"ranking is made again. The top group is every district ranked {config.RISK_TOP_DISTRICTS} or better under "
        f"equal weights: {len(top)} districts.",
        "",
        "| Weighted double | Weights (depletion : rainfall : extraction) | Stay in the top group | Join | Leave | "
        "Largest move (places) |",
        "|---|---|---:|---|---|---:|",
        *sensitivity_table(check, len(top)),
        "",
        "## What the extraction score does and does not show",
        "",
        "It counts tubewells and people per km², taken from the 2024 and 2023 censuses. It is not a measured "
        "withdrawal, and the groundwater model behind the depletion score has no pumping in it (Part 4).",
        "",
        f"Part 4's evidence test: {analysis.evidence_conclusion(evidence)}",
        "",
        extraction_wording(evidence),
        "",
        "## Limitations",
        "",
        "- **Order, not size.** A district scoring 100 may be only slightly worse than one scoring 95.",
        f"- **Relative to these {districts} districts.** Every district gets a rank, even if all were doing well; the "
        "index is not an absolute measure of risk.",
        "- **Equal weights are a choice.** The sensitivity check shows what changes when one component counts double.",
        f"- **Coarse rainfall scores.** The rainfall deficit score takes only {rainfall_scores.nunique()} different "
        f"values across the {districts} districts, because each latest 12-month total is compared with only {windows} "
        "years. It also changes every month as the 12-month window moves.",
        "- **Depletion uses the slope only,** not whether the trend is significant. Part 4 found the plain trend test "
        "overconfident. The floor in the groundwater values (Part 5) also limits how far a district's storage can "
        "fall, so slopes in floor-bound districts may understate a decline.",
        "- **Demand data are snapshots** (population 2023, tubewells 2024), compared with trends from 2003 onward.",
        "- **Marked districts:** see the marks under the ranking table.",
        "- **Districts are smaller than GRACE can separate** (Part 4), so differences between districts rest heavily "
        "on the model.",
        "",
        f"Data source: {config.SOURCE_LINE.removeprefix('Source: ')}.",
        "",
    ])


def save_charts(risk_rows, inputs, shapes, figures_dir):
    """Take the risk rows, the score inputs and the district shapes; save the ranking chart and the risk map."""
    order = ranked(risk_rows)
    table = component_parts(order).assign(label=[
        f"{row.rank}  {analysis.DISTRICT_BY_ID[row.district_id]}{district_marks(row.district_id, inputs)}"
        for row in order.itertuples()])
    as_of = stress.month_name(risk_rows["as_of_month"].iloc[0])
    marks_note = "\n".join(f"{mark} {meaning[0].upper()}{meaning[1:]}." for mark, meaning in MARKS.values())
    plots.save_chart(plots.ranking_bars(
        table, f"Composite risk index, {as_of}",
        "Each bar is split into its three equal-weight parts; its length is the composite score.",
        f"{config.DISTRICT_AVERAGE_NOTE}\n{marks_note}"), Path(figures_dir) / RANKING_CHART)

    top = order[order["rank"] <= config.RISK_TOP_DISTRICTS]
    named = plots.label_positions(shapes, {row.district_id: f"{row.rank} {analysis.DISTRICT_BY_ID[row.district_id]}"
                                           for row in top.itertuples()})
    plots.save_chart(plots.risk_map(
        shapes, dict(zip(risk_rows["district_id"], risk_rows["composite_score"])), named,
        f"Composite risk score, {as_of}",
        f"Darker is more urgent. Named: the districts ranked {config.RISK_TOP_DISTRICTS} or better, with their rank.",
        config.DISTRICT_AVERAGE_NOTE, "Composite risk score (0 to 100)"), Path(figures_dir) / RISK_MAP)


# --- Run everything ---

def run_risk_index(combined_csv=config.COMBINED_CSV, demand_csv=config.DEMAND_CSV,
                   districts_geojson=config.DISTRICTS_GEOJSON, report_path=config.RISK_REPORT,
                   figures_dir=config.FIGURES_DIR):
    """Work out the risk index from the project's files, then write the report and its charts. Returns the report."""
    groundwater, rainfall = clean.split_combined(combined_csv)
    demand_rows = clean.build_demand_rows(demand_csv)
    district_rows = clean.build_district_rows(districts_geojson)
    trends = analysis.build_trend_rows(groundwater, rainfall)
    deficit = analysis.rainfall_deficit_rows(rainfall)
    risk_rows = build_risk_rows(trends, deficit, demand_rows, groundwater["month"].max())
    evidence = analysis.build_evidence_rows(trends, demand_rows, analysis.district_latitudes(district_rows))
    inputs = score_inputs(trends, deficit, demand_rows)

    save_charts(risk_rows, inputs, plots.district_shapes(district_rows), figures_dir)
    report = build_report(risk_rows, inputs, deficit, evidence)
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    # A fixed line ending gives byte-identical output on every computer.
    Path(report_path).write_text(report, encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    run_risk_index()
    logger.info("Wrote the report to %s", config.RISK_REPORT)
    logger.info("Wrote the charts to %s", config.FIGURES_DIR)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

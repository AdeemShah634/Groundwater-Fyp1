"""How the forecasting models compare, and why the model shown was chosen: two forecasting models, ARIMA and Prophet,
and two yardsticks (simple guesses).

Plain Python. It summarises the backtest results the pipeline already saved, using the accuracy report's own
calculations in core/evaluate.py, so the website and the report always agree. It fits no model. It lives apart from
core/evaluate.py because that file's text is part of the forecast fingerprint: a change there forces a refit.
It also holds the reliable horizon H (step S3), which judges the forecast in blocks of 3 months ahead, and its report.
"""

import logging

import pandas as pd

from core import clean, config, evaluate

logger = logging.getLogger(__name__)

MODELS = evaluate.MODELS  # The model shown first, then the others kept for comparison
CHOOSING = "choosing"  # The cut-offs that chose each model's setting (config.TUNING_ORIGINS)
REPORTING = "reporting"  # The cut-offs whose accuracy is reported (config.REPORTING_ORIGINS)
GROUP_CUTOFFS = {CHOOSING: config.TUNING_ORIGINS, REPORTING: config.REPORTING_ORIGINS}


def group_summary(rows, name):
    """Take the backtest rows of one group of cut-offs and its name; return (summary dict, errors per district).

    The score is Part 5's: a model's RMSE in each district over every forecast in the group, averaged over the
    districts, so every district counts the same. A model wins a district when its RMSE there is the lowest.
    """
    errors = evaluate.district_errors(rows)
    scores = errors.mean()
    wins = evaluate.wins(errors)
    summary = {
        "group": name,
        "used_for_tuning": name == CHOOSING,
        "cutoffs": sorted({evaluate.month_text(origin) for origin in rows["origin"]}),
        "first_forecast_month": evaluate.month_text(rows["month"].min()),
        "last_forecast_month": evaluate.month_text(rows["month"].max()),
        "districts": len(errors),
        "models": [{"model": model, "score_mm": float(scores[model]), "district_wins": int(wins[model])}
                   for model in MODELS],
    }
    return summary, errors


def comparison(backtest, accuracy):
    """Take the stored backtest rows and accuracy rows; return the comparison for the website's model page.

    A dict with: groups (the choosing cut-offs first, then the reporting ones), by_horizon_year (the middle
    district's RMSE and MAE and the band coverage, reporting cut-offs only), and the two sentences of the accuracy
    report: verdict (reporting cut-offs) and choice_check (choosing cut-offs).
    """
    choosing, choosing_errors = group_summary(backtest[evaluate.from_tuning_cutoff(backtest)], CHOOSING)
    reported = evaluate.reported_rows(backtest)
    reporting, reporting_errors = group_summary(reported, REPORTING)
    rmse = evaluate.middle_district(accuracy, "rmse_mm")
    mae = evaluate.middle_district(accuracy, "mae_mm")
    coverage = evaluate.band_coverage(reported)
    by_year = [{"horizon_year": int(year), "model": model,
                "median_rmse_mm": float(rmse.at[year, model]), "median_mae_mm": float(mae.at[year, model]),
                "coverage_pct": float(coverage.at[year, model]) if model in coverage.columns else None}
               for year in rmse.index for model in MODELS]
    return {"groups": [choosing, reporting], "by_horizon_year": by_year,
            "verdict": evaluate.accuracy_verdict(reporting_errors),
            "choice_check": evaluate.choice_check(choosing_errors)}


def number_or_none(value):
    """Take a number; return it as a float, or None if it is empty (JSON has no NaN)."""
    return None if pd.isna(value) else float(value)


def track_record(rows):
    """Take one district's backtest rows of one model (db.read_district_backtest); return one dict per cut-off.

    Each holds the cut-off ('YYYY-MM'), the forecast made from it with its band, the real values of those months,
    and that forecast's RMSE, MAE and band coverage: the accuracy report's own calculation (evaluate.error_summary).
    """
    summary = evaluate.error_summary(rows, ["origin"]).set_index("origin")
    return [{"origin": origin, "rmse_mm": float(summary.at[origin, "rmse_mm"]),
             "mae_mm": float(summary.at[origin, "mae_mm"]),
             "coverage_pct": number_or_none(summary.at[origin, "coverage_pct"]),
             "months": cut_off["month"].tolist(),
             **{column: [number_or_none(value) for value in cut_off[column]]
                for column in ("predicted_mm", "lower_mm", "upper_mm", "actual_mm")}}
            for origin, cut_off in rows.groupby("origin", sort=True)]


# --- Blocks of forecast months (the S3 reliable horizon) ---

def cutoff_group(rows):
    """Take backtest rows; return each row's group of cut-offs: CHOOSING or REPORTING."""
    return evaluate.from_tuning_cutoff(rows).map({True: CHOOSING, False: REPORTING})


def block_number(horizon_month, block_months):
    """Take months ahead (1 = the first forecast month) and a block size; return each month's block, counting from 1."""
    return (horizon_month - 1) // block_months + 1


def with_block_months(table, block_months):
    """Take a table with a block column and the block size; return it with each block's first and last month ahead."""
    return table.assign(first_month=(table["block"] - 1) * block_months + 1, last_month=table["block"] * block_months)


def months_until_first_failure(table, column, block_months):
    """Take a table with one row per group of cut-offs and block, the name of its True-or-False column, and the block
    size; return how many forecast months there are from month 1 to the end of the last block that is True on both
    groups, before the first block that is not: 0 when the first block is not, every month when none fails.

    Stops if a block or a group is missing, because a missing row must never count as a pass.
    """
    blocks = sorted(table["block"].unique())
    groups = table.groupby("block")["group"].nunique()
    if blocks != list(range(1, len(blocks) + 1)) or (groups != len((CHOOSING, REPORTING))).any():
        raise ValueError("Every block from 1 on needs a row for both groups of cut-offs")
    both = table.groupby("block")[column].all()
    failed = both.index[~both.to_numpy()]
    last_block = failed[0] - 1 if len(failed) else both.index[-1]
    return int(last_block * block_months)


# --- The reliable horizon H (BUILD_PLAN_V3 step S3; the rule is written out in core/config.py) ---

def reliability_blocks(backtest, model=config.MODEL_SHOWN):
    """Take the stored backtest rows; return the S3 reliability test: one row per group of cut-offs and block of
    RELIABLE_BLOCK_MONTHS forecast months, for the model shown unless another model is named.

    In each district, a model's RMSE in a block is taken over every forecast of that group for the block's months.
    Columns: group, block; beats_<yardstick> (districts where the model's RMSE is lower than that yardstick's, for
    information); beats_all (districts where it is lower than every yardstick's: the count rule (a) reads; a tie is no
    win); forecasts (how many forecasts of the model the block holds); coverage_pct (how often the model's 80% band
    held the real value, all districts, cut-offs and months of the block together, %); score_<model> (Part 5's score
    in the block: each district's RMSE, averaged over the districts, mm); enough_districts (rule (a) met), band_holds
    (rule (b) met) and reliable (both met on this group); first_month and last_month (months ahead).
    """
    models = [model, *config.RELIABLE_YARDSTICKS]
    keys = ["group", "block"]
    rows = backtest[backtest["model"].isin(models)]
    rows = rows.assign(group=cutoff_group(rows), block=block_number(rows["horizon_month"], config.RELIABLE_BLOCK_MONTHS))
    errors = evaluate.error_summary(rows, [*keys, "district_id", "model"]).pivot(
        index=[*keys, "district_id"], columns="model", values="rmse_mm")
    lower = pd.DataFrame({yardstick: errors[model] < errors[yardstick] for yardstick in config.RELIABLE_YARDSTICKS})
    table = lower.groupby(level=keys).sum().add_prefix("beats_")
    table["beats_all"] = lower.all(axis=1).groupby(level=keys).sum()
    shown = rows[rows["model"] == model]
    table["forecasts"] = shown.groupby(keys).size()
    table["coverage_pct"] = evaluate.error_summary(shown, keys).set_index(keys)["coverage_pct"]
    table = table.join(errors[models].groupby(level=keys).mean().add_prefix("score_"))
    table["enough_districts"] = table["beats_all"] >= config.RELIABLE_MIN_DISTRICTS
    # Rounded so that the last digit of a division cannot decide a share of exactly RELIABLE_MIN_COVERAGE_PCT
    table["band_holds"] = table["coverage_pct"].round(9) >= config.RELIABLE_MIN_COVERAGE_PCT
    table["reliable"] = table["enough_districts"] & table["band_holds"]
    return with_block_months(table.reset_index(), config.RELIABLE_BLOCK_MONTHS)


def reliable_horizon(blocks):
    """Take the reliability test; return H: how many forecast months, from month 1, lie in blocks that are reliable on
    both groups of cut-offs, stopping at the first block that is not (0 when months 1 to 3 are not)."""
    return months_until_first_failure(blocks, "reliable", config.RELIABLE_BLOCK_MONTHS)


def without_flood_months(backtest):
    """Take backtest rows; return them without the forecast months from config.FLOOD_FIRST_MONTH on (the 2022 floods)."""
    return backtest[backtest["month"].astype(str).str[:7] < config.FLOOD_FIRST_MONTH]


def flood_check(backtest):
    """Take the stored backtest rows; return the reporting cut-offs' reliability test with every month and without the
    2022 flood months side by side (the columns ending in _without_floods): one row per block. Only the reporting
    cut-offs reach those months. An explanation only: H always comes from every month."""
    columns = ["block", "first_month", "last_month", "forecasts", "beats_all", "coverage_pct",
               *(f"score_{model}" for model in (config.MODEL_SHOWN, *config.RELIABLE_YARDSTICKS))]
    tables = [reliability_blocks(rows) for rows in (backtest, without_flood_months(backtest))]
    every, without = (table.loc[table["group"] == REPORTING, columns] for table in tables)
    return every.merge(without, on=["block", "first_month", "last_month"], suffixes=("", "_without_floods"))


def rule_outcome(comparison):
    """Take the comparison; return what the model rule decides: Part 5's rule, fixed as the A4 rule on 21 November 2026
    (CLAUDE.md section 9) and applied by BUILD_PLAN_V3 step S2 to ARIMA and Prophet.

    1. Choose: of the forecasting models (config.FORECASTING_MODELS), the lower score on the choosing cut-offs.
    2. Confirm: the chosen model must also have the lowest score of those models on the reporting cut-offs.
    3. Seasonal-naive is only a yardstick: if it scores lower than the chosen model on either group, the rule stops.
    4. A winner other than the model shown is not switched to here: that needs the project owner's approval.
    The normal year is a yardstick too, so it is never a candidate. Returns a dict: chosen (step 1),
    best_on_reporting, confirmed, naive_lower_than_chosen (per group), winner (None when the rule stops) and
    stop_reasons (sentences for the report; empty when the winner may be shown).
    """
    scores = {group["group"]: {row["model"]: row["score_mm"] for row in group["models"]}
              for group in comparison["groups"]}
    candidates = [model for model in scores[CHOOSING] if model in config.FORECASTING_MODELS]
    chosen = min(candidates, key=lambda model: scores[CHOOSING][model])
    best_on_reporting = min(candidates, key=lambda model: scores[REPORTING][model])
    naive_lower = {group: scores[group][config.MODEL_SEASONAL_NAIVE] < scores[group][chosen]
                   for group in (CHOOSING, REPORTING)}
    reasons = []
    if best_on_reporting != chosen:
        reasons.append(f"The choosing cut-offs pick {evaluate.label(chosen)}, but {evaluate.label(best_on_reporting)} "
                       "scores lower on the reporting cut-offs, so the two groups disagree.")
    reasons += [f"Seasonal-naive scores lower than {evaluate.label(chosen)} on the {group} cut-offs."
                for group, lower in naive_lower.items() if lower]
    return {"chosen": chosen, "best_on_reporting": best_on_reporting, "confirmed": best_on_reporting == chosen,
            "naive_lower_than_chosen": naive_lower, "winner": None if reasons else chosen, "stop_reasons": reasons}


# --- The reliable-horizon report (docs/reports/reliable-horizon.md; the pipeline writes it) ---

def cutoffs_text(group):
    """Take a group of cut-offs; return its name and dates in words, such as 'choosing (2009-05 to 2012-05)'."""
    origins = GROUP_CUTOFFS[group]
    return f"{group} ({origins[0]} to {origins[-1]})"


def span_text(row):
    """Take a row with first_month and last_month; return the months ahead it covers, such as '1–3'."""
    return f"{row.first_month}–{row.last_month}"


def failure_reasons(rows):
    """Take one block's rows of the reliability test, one per group of cut-offs; return why the block is not reliable,
    as parts of a sentence (none when it is)."""
    shown = evaluate.label(config.MODEL_SHOWN)
    reasons = []
    for row in rows.itertuples():
        if not row.enough_districts:
            against = evaluate.in_words([f"{evaluate.label(yardstick)} in {getattr(row, f'beats_{yardstick}')}"
                                         for yardstick in config.RELIABLE_YARDSTICKS])
            reasons.append(f"on the {row.group} cut-offs, {shown} beat both yardsticks in only {row.beats_all} of "
                           f"{len(config.DISTRICT_NAMES)} districts, where {config.RELIABLE_MIN_DISTRICTS} are needed "
                           f"(it beat {against})")
        if not row.band_holds:
            reasons.append(f"on the {row.group} cut-offs, its 80% band held the real value only {row.coverage_pct:.0f}% "
                           f"of the time, where {config.RELIABLE_MIN_COVERAGE_PCT}% is needed")
    return reasons


def horizon_sentences(blocks, horizon):
    """Take the reliability test and H; return, in plain sentences, what decided H and how each group of cut-offs did."""
    total = blocks["block"].nunique()
    if horizon == config.FORECAST_HORIZON_MONTHS:
        decided = f"Every block was reliable on both groups of cut-offs, so all {horizon} months count."
    else:
        block = horizon // config.RELIABLE_BLOCK_MONTHS + 1
        deciding = blocks[blocks["block"] == block]
        span = f"months {deciding['first_month'].iloc[0]} to {deciding['last_month'].iloc[0]}"
        opening = (f"Not even {span} were reliable" if horizon == 0 else
                   f"Months 1 to {horizon} were reliable on both groups of cut-offs, but {span} were not")
        later = blocks[blocks["block"] > block].groupby("block")["reliable"].all()
        after = (f"{int(later.sum())} later blocks were reliable on both groups, but they do not count: H stops at the "
                 "first block that is not." if later.any() else "No later block was reliable on both groups either.")
        decided = f"{opening}: {'; '.join(failure_reasons(deciding))}. {after}"
    passed = blocks.groupby("group")["reliable"].sum()
    each = (f"Taken one group at a time, {int(passed[CHOOSING])} of {total} blocks passed on the "
            f"{cutoffs_text(CHOOSING)} cut-offs and {int(passed[REPORTING])} of {total} on the "
            f"{cutoffs_text(REPORTING)} cut-offs.")
    return [decided, each]


def rule_table(blocks, horizon):
    """Take the reliability test and H; return the rule's result per block as the lines of a Markdown table."""
    shown = evaluate.label(config.MODEL_SHOWN)
    districts = len(config.DISTRICT_NAMES)
    lines = [f"| Months ahead | Choosing: districts where {shown} beat both (of {districts}) | Choosing: band held | "
             f"Reporting: districts where {shown} beat both (of {districts}) | Reporting: band held | Reliable |",
             "|---|---:|---:|---:|---:|---|"]
    for _, rows in blocks.groupby("block"):
        by_group = rows.set_index("group")
        failed = [group for group in (CHOOSING, REPORTING) if not by_group.at[group, "reliable"]]
        last_month = by_group["last_month"].iloc[0]
        verdict = (f"no ({' and '.join(failed)})" if failed else
                   "yes" if last_month <= horizon else "yes, but after a block that failed")
        cells = [span_text(next(rows.itertuples()))]
        for group in (CHOOSING, REPORTING):
            cells += [str(by_group.at[group, "beats_all"]), f"{by_group.at[group, 'coverage_pct']:.0f}%"]
        lines.append("| " + " | ".join([*cells, verdict]) + " |")
    return lines


def error_table(blocks, group):
    """Take the reliability test and a group of cut-offs; return that group's errors per block as Markdown lines."""
    shown = evaluate.label(config.MODEL_SHOWN)
    models = [config.MODEL_SHOWN, *config.RELIABLE_YARDSTICKS]
    headings = [*(f"{evaluate.label(model)} (mm)" for model in models),
                *(f"{shown} beat {evaluate.label(yardstick)}" for yardstick in config.RELIABLE_YARDSTICKS),
                f"{shown} beat both"]
    lines = ["| Months ahead | " + " | ".join(headings) + " |", "|---|" + "---:|" * len(headings)]
    for row in blocks[blocks["group"] == group].itertuples():
        cells = [span_text(row), *(f"{getattr(row, f'score_{model}'):.2f}" for model in models),
                 *(str(getattr(row, f"beats_{yardstick}")) for yardstick in config.RELIABLE_YARDSTICKS),
                 str(row.beats_all)]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def flood_sentences(flood, horizon):
    """Take the flood check and H; return what leaving out the flood months shows, in plain sentences."""
    changed = flood[flood["forecasts"] != flood["forecasts_without_floods"]]
    if changed.empty:
        return ["No reporting forecast reaches the flood months, so nothing changes."]
    shown = evaluate.label(config.MODEL_SHOWN)
    first = int(changed["first_month"].min())
    changes = evaluate.in_words([f"of {evaluate.label(model)} from {changed[f'score_{model}'].mean():.1f} to "
                                 f"{changed[f'score_{model}_without_floods'].mean():.1f} mm"
                                 for model in (config.MODEL_SHOWN, *config.RELIABLE_YARDSTICKS)])
    difference = changed["beats_all_without_floods"] - changed["beats_all"]
    sentences = [f"Months 1 to {first - 1} are the same either way: no reporting forecast reaches "
                 f"{config.FLOOD_FIRST_MONTH} that soon." if first > 1 else "Every block holds some flood months.",
                 f"From month {first} on, leaving the flood months out changes the average score {changes}.",
                 f"In those {len(changed)} blocks, {shown} would beat both yardsticks in more districts in "
                 f"{int((difference > 0).sum())}, in fewer in {int((difference < 0).sum())} and in as many in "
                 f"{int((difference == 0).sum())}.",
                 f"Without them, the later blocks rest on fewer forecasts, down to "
                 f"{changed['forecasts_without_floods'].min()} of {changed['forecasts'].max()}, so those figures are "
                 "less certain."]
    if horizon < config.FORECAST_HORIZON_MONTHS:
        deciding = next(flood[flood["block"] == horizon // config.RELIABLE_BLOCK_MONTHS + 1].itertuples())
        span = f"months {deciding.first_month} to {deciding.last_month}"
        if deciding.forecasts == deciding.forecasts_without_floods:
            sentences.append(f"The block that ends H ({span}) holds no flood month, so the floods do not explain H.")
        else:
            sentences.append(f"The block that ends H ({span}) holds flood months: without them, {shown} would beat both "
                             f"yardsticks in {deciding.beats_all_without_floods} districts instead of "
                             f"{deciding.beats_all} on the reporting cut-offs, and its band would hold the real value "
                             f"{deciding.coverage_pct_without_floods:.0f}% of the time instead of "
                             f"{deciding.coverage_pct:.0f}%.")
    sentences.append("This is an explanation only: H and every official figure use every month.")
    return sentences


def flood_table(flood):
    """Take the flood check; return it as Markdown lines, each cell 'every month / without the flood months'."""
    shown = evaluate.label(config.MODEL_SHOWN)
    columns = [("Forecasts", "forecasts", "{:.0f}"),
               *((f"{evaluate.label(model)} (mm)", f"score_{model}", "{:.2f}")
                 for model in (config.MODEL_SHOWN, *config.RELIABLE_YARDSTICKS)),
               (f"{shown} beat both", "beats_all", "{:.0f}"), ("Band held", "coverage_pct", "{:.0f}%")]
    lines = ["| Months ahead | " + " | ".join(heading for heading, _, _ in columns) + " |",
             "|---|" + "---:|" * len(columns)]
    for row in flood.itertuples(index=False):
        values = row._asdict()
        cells = [span_text(row), *(f"{style.format(values[column])} / {style.format(values[column + '_without_floods'])}"
                                   for _, column, style in columns)]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def build_horizon_report(blocks, flood, horizon):
    """Take the reliability test, the flood check and H; return the reliable-horizon report as Markdown text."""
    shown = evaluate.label(config.MODEL_SHOWN)
    yardsticks = evaluate.in_words([evaluate.label(yardstick) for yardstick in config.RELIABLE_YARDSTICKS])
    forecasts_each = {group: len(origins) * config.RELIABLE_BLOCK_MONTHS for group, origins in GROUP_CUTOFFS.items()}
    warning = ([] if horizon == config.RELIABLE_HORIZON_MONTHS else
               [f"**Warning:** the rule now gives H = {horizon} months, but `core/config.py` says "
                f"{config.RELIABLE_HORIZON_MONTHS}. H must be decided again.", ""])
    horizon_months = config.FORECAST_HORIZON_MONTHS
    lines = [
        "# The reliable horizon H (step S3)", "",
        "Written by `python -m scripts.run_pipeline` from the saved backtest results: do not edit it by hand. Values "
        "are groundwater stored in mm, each an average over a whole district at about 28 km resolution, not a "
        "measurement at a single well.", "",
        *warning,
        f"**H = {horizon} months.** H counts the forecast months, from month 1 on, that passed the rule below without "
        "a gap.", "",
        "## In simple words", "",
        "The monthly forecast was tested on the past, as if it had been made at each cut-off, 3 months ahead at a "
        f"time. A block of 3 months counts as reliable only if {shown}, the model shown, beat both simple guesses (the "
        "same month last year, called seasonal-naive, and the usual level for that month, called the normal year) in "
        f"most districts (at least {config.RELIABLE_MIN_DISTRICTS} of {len(config.DISTRICT_NAMES)}), and its 80% range "
        f"held the real value at least {config.RELIABLE_MIN_COVERAGE_PCT}% of the time, in both groups of past tests. "
        "H is where the first block fails.", "",
        " ".join(horizon_sentences(blocks, horizon)), "",
        "## The rule", "",
        "- Fixed in `core/config.py` on 27 November 2026 and committed before it was run on the real data. Already "
        "seen then: the errors per horizon year and over all 60 months (step S2). Not yet computed then: any 3-month "
        "figure.",
        f"- The {horizon_months} forecast months are split into blocks of {config.RELIABLE_BLOCK_MONTHS} (months 1–3, "
        f"4–6, …, {horizon_months - config.RELIABLE_BLOCK_MONTHS + 1}–{horizon_months}).",
        f"- A block is reliable only if, on both groups of cut-offs, the {cutoffs_text(CHOOSING)} and the "
        f"{cutoffs_text(REPORTING)} ones, {shown}:",
        f"  - (a) has a lower RMSE (the typical size of a miss in mm; large misses count more) than {yardsticks} in "
        f"at least {config.RELIABLE_MIN_DISTRICTS} of the {len(config.DISTRICT_NAMES)} districts, the same districts "
        "beating both (a tie is no win); and",
        f"  - (b) has an 80% band that held the real value at least {config.RELIABLE_MIN_COVERAGE_PCT}% of the time, "
        "all districts, cut-offs and months of the block counted together.",
        "- H is the end of the last reliable block, counting from month 1 without a gap. H can be 0.",
        f"- A district's RMSE in a block comes from only {forecasts_each[CHOOSING]} forecasts on the choosing cut-offs "
        f"and {forecasts_each[REPORTING]} on the reporting ones, so the district counts move with chance.",
        f"- {shown}'s setting was chosen on the choosing cut-offs (Part 5), which if anything favours it there.", "",
        "## Result per block", "",
        *rule_table(blocks, horizon), "",
        "## Errors per block", "",
        "Part 5's score: each district's RMSE in the block, averaged over the districts (mm).", "",
        f"**The {cutoffs_text(CHOOSING)} cut-offs**", "",
        *error_table(blocks, CHOOSING), "",
        f"**The {cutoffs_text(REPORTING)} cut-offs**", "",
        *error_table(blocks, REPORTING), "",
        "## The 2022 floods (an explanation only)", "",
        "The reporting forecasts include the floods of 2022. This table repeats the reporting cut-offs' figures "
        f"without the forecast months from {config.FLOOD_FIRST_MONTH} on. Each cell: every month / without the flood "
        "months.", "",
        " ".join(flood_sentences(flood, horizon)), "",
        *flood_table(flood),
    ]
    return "\n".join(lines) + "\n"


def saved_reliability(backtest_csv=config.BACKTEST_CSV):
    """Take the saved backtest file; return (its rows, the reliability test, H).

    If the rule's H differs from config.RELIABLE_HORIZON_MONTHS, the log and the report say so, and a test fails until
    H is decided again: H is never changed here.
    """
    backtest = clean.build_backtest_rows(backtest_csv)
    blocks = reliability_blocks(backtest)
    horizon = reliable_horizon(blocks)
    if horizon != config.RELIABLE_HORIZON_MONTHS:
        logger.warning("The reliable-horizon rule now gives H = %d months, but core/config.py says %d: decide again",
                       horizon, config.RELIABLE_HORIZON_MONTHS)
    return backtest, blocks, horizon


def write_horizon_report(backtest_csv=config.BACKTEST_CSV, report_path=config.RELIABLE_HORIZON_REPORT):
    """Take the saved backtest file and the report's path; write the reliable-horizon report from the saved results
    and return H."""
    backtest, blocks, horizon = saved_reliability(backtest_csv)
    report_path.write_text(build_horizon_report(blocks, flood_check(backtest), horizon), encoding="utf-8")
    return horizon

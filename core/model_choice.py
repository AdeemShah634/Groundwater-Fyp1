import pandas as pd

from core import clean, config, evaluate

MODELS = evaluate.MODELS
CHOOSING = "choosing"
REPORTING = "reporting"
GROUP_CUTOFFS = {CHOOSING: config.TUNING_ORIGINS, REPORTING: config.REPORTING_ORIGINS}
SHOWN, YARDSTICK = config.MODEL_SHOWN, config.RELIABLE_YARDSTICK


def group_summary(rows, name):
    errors = evaluate.district_errors(rows)
    misses = evaluate.district_errors(rows, "mae_mm")
    scores = errors.mean()
    mae = misses.mean()
    wins = evaluate.wins(errors)
    summary = {
        "group": name,
        "used_for_tuning": name == CHOOSING,
        "cutoffs": sorted({evaluate.month_text(origin) for origin in rows["origin"]}),
        "first_forecast_month": evaluate.month_text(rows["month"].min()),
        "last_forecast_month": evaluate.month_text(rows["month"].max()),
        "districts": len(errors),
        "models": [{"model": model, "score_mm": float(scores[model]), "mae_mm": float(mae[model]),
                    "district_wins": int(wins[model])} for model in MODELS],
        "by_district": [{"district_id": int(district_id), "model": model,
                         "rmse_mm": float(errors.at[district_id, model]),
                         "mae_mm": float(misses.at[district_id, model])}
                        for district_id in errors.index for model in MODELS],
    }
    return summary, errors


def comparison(backtest, accuracy):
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
            "choice_check": evaluate.choice_check(choosing_errors),
            "reliable_horizon": horizon_answer(reliability_blocks(backtest))}


def cutoff_group(rows):
    return evaluate.from_tuning_cutoff(rows).map({True: CHOOSING, False: REPORTING})


def block_number(horizon_month, block_months):
    return (horizon_month - 1) // block_months + 1


def with_block_months(table, block_months):
    return table.assign(first_month=(table["block"] - 1) * block_months + 1, last_month=table["block"] * block_months)


def months_until_first_failure(table, column, block_months):
    blocks = sorted(table["block"].unique())
    groups = table.groupby("block")["group"].nunique()
    if blocks != list(range(1, len(blocks) + 1)) or (groups != len((CHOOSING, REPORTING))).any():
        raise ValueError("Every block from 1 on needs a row for both groups of cut-offs")
    both = table.groupby("block")[column].all()
    failed = both.index[~both.to_numpy()]
    last_block = failed[0] - 1 if len(failed) else both.index[-1]
    return int(last_block * block_months)


def reliability_blocks(backtest):
    keys = ["group", "block"]
    rows = backtest[backtest["model"].isin([SHOWN, YARDSTICK])]
    rows = rows.assign(group=cutoff_group(rows), block=block_number(rows["horizon_month"], config.RELIABLE_BLOCK_MONTHS))
    errors = evaluate.error_summary(rows, [*keys, "district_id", "model"]).pivot(
        index=[*keys, "district_id"], columns="model", values="rmse_mm")
    table = (errors[SHOWN] < errors[YARDSTICK]).groupby(level=keys).sum().to_frame("beats_yardstick")
    shown = rows[rows["model"] == SHOWN]
    table["forecasts"] = shown.groupby(keys).size()
    table["coverage_pct"] = evaluate.error_summary(shown, keys).set_index(keys)["coverage_pct"]
    table = table.join(errors.groupby(level=keys).mean().add_prefix("score_"))
    table["enough_districts"] = table["beats_yardstick"] >= config.RELIABLE_MIN_DISTRICTS
    table["band_holds"] = table["coverage_pct"].round(9) >= config.RELIABLE_MIN_COVERAGE_PCT
    table["reliable"] = table["enough_districts"] & table["band_holds"]
    return with_block_months(table.reset_index(), config.RELIABLE_BLOCK_MONTHS)


def reliable_horizon(blocks):
    return months_until_first_failure(blocks, "reliable", config.RELIABLE_BLOCK_MONTHS)


def horizon_answer(blocks):
    horizon = reliable_horizon(blocks)
    return {"horizon_months": horizon, "block_months": config.RELIABLE_BLOCK_MONTHS,
            "min_districts": config.RELIABLE_MIN_DISTRICTS, "min_coverage_pct": config.RELIABLE_MIN_COVERAGE_PCT,
            "reason": horizon_sentences(blocks, horizon)[0]}


def without_flood_months(backtest):
    return backtest[backtest["month"].astype(str).str[:7] < config.FLOOD_FIRST_MONTH]


def flood_check(backtest):
    columns = ["block", "first_month", "last_month", "forecasts", "beats_yardstick", "coverage_pct",
               f"score_{SHOWN}", f"score_{YARDSTICK}"]
    tables = [reliability_blocks(rows) for rows in (backtest, without_flood_months(backtest))]
    every, without = (table.loc[table["group"] == REPORTING, columns] for table in tables)
    return every.merge(without, on=["block", "first_month", "last_month"], suffixes=("", "_without_floods"))


def rule_outcome(comparison):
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
    reasons += [f"Seasonal naive scores lower than {evaluate.label(chosen)} on the {group} cut-offs."
                for group, lower in naive_lower.items() if lower]
    return {"chosen": chosen, "best_on_reporting": best_on_reporting, "confirmed": best_on_reporting == chosen,
            "naive_lower_than_chosen": naive_lower, "winner": None if reasons else chosen, "stop_reasons": reasons}


def cutoffs_text(group):
    origins = GROUP_CUTOFFS[group]
    return f"{group} ({origins[0]} to {origins[-1]})"


def span_text(row):
    return f"{row.first_month}–{row.last_month}"


def failure_reasons(rows):
    reasons = []
    for row in rows.itertuples():
        if not row.enough_districts:
            reasons.append(f"on the {row.group} cut-offs, {evaluate.label(SHOWN)} beat {evaluate.label(YARDSTICK)} in "
                           f"only {row.beats_yardstick} of {len(config.DISTRICT_NAMES)} districts, where "
                           f"{config.RELIABLE_MIN_DISTRICTS} are needed")
        if not row.band_holds:
            reasons.append(f"on the {row.group} cut-offs, its 80% band held the real value only {row.coverage_pct:.1f}% "
                           f"of the time, where {config.RELIABLE_MIN_COVERAGE_PCT}% is needed")
    return reasons


def horizon_sentences(blocks, horizon):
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


def beat_heading():
    return f"{evaluate.label(SHOWN)} beat {evaluate.label(YARDSTICK)}"


def rule_table(blocks, horizon):
    won = f"districts where {beat_heading()} (of {len(config.DISTRICT_NAMES)})"
    lines = [f"| Months ahead | Choosing: {won} | Choosing: band held | Reporting: {won} | Reporting: band held | "
             "Reliable |",
             "|---|---:|---:|---:|---:|---|"]
    for _, rows in blocks.groupby("block"):
        by_group = rows.set_index("group")
        failed = [group for group in (CHOOSING, REPORTING) if not by_group.at[group, "reliable"]]
        last_month = by_group["last_month"].iloc[0]
        verdict = (f"no ({' and '.join(failed)})" if failed else
                   "yes" if last_month <= horizon else "yes, but after a block that failed")
        cells = [span_text(next(rows.itertuples()))]
        for group in (CHOOSING, REPORTING):
            cells += [str(by_group.at[group, "beats_yardstick"]), f"{by_group.at[group, 'coverage_pct']:.1f}%"]
        lines.append("| " + " | ".join([*cells, verdict]) + " |")
    return lines


def error_table(blocks, group):
    headings = [*(f"{evaluate.label(model)} (mm)" for model in (SHOWN, YARDSTICK)), beat_heading()]
    lines = ["| Months ahead | " + " | ".join(headings) + " |", "|---|" + "---:|" * len(headings)]
    for row in blocks[blocks["group"] == group].itertuples():
        cells = [span_text(row), *(f"{getattr(row, f'score_{model}'):.2f}" for model in (SHOWN, YARDSTICK)),
                 str(row.beats_yardstick)]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def flood_sentences(flood, horizon):
    changed = flood[flood["forecasts"] != flood["forecasts_without_floods"]]
    if changed.empty:
        return ["No reporting forecast reaches the flood months, so nothing changes."]
    shown, yardstick = evaluate.label(SHOWN), evaluate.label(YARDSTICK)
    first = int(changed["first_month"].min())
    changes = evaluate.in_words([f"of {evaluate.label(model)} from {changed[f'score_{model}'].mean():.1f} to "
                                 f"{changed[f'score_{model}_without_floods'].mean():.1f} mm"
                                 for model in (SHOWN, YARDSTICK)])
    difference = changed["beats_yardstick_without_floods"] - changed["beats_yardstick"]
    sentences = [f"Months 1 to {first - 1} are the same either way: no reporting forecast reaches "
                 f"{config.FLOOD_FIRST_MONTH} that soon." if first > 1 else "Every block holds some flood months.",
                 f"From month {first} on, leaving the flood months out changes the average score {changes}.",
                 f"In those {len(changed)} blocks, {shown} would beat {yardstick} in more districts in "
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
            sentences.append(f"The block that ends H ({span}) holds flood months: without them, {shown} would beat "
                             f"{yardstick} in {deciding.beats_yardstick_without_floods} districts instead of "
                             f"{deciding.beats_yardstick} on the reporting cut-offs, and its band would hold the real "
                             f"value {deciding.coverage_pct_without_floods:.1f}% of the time instead of "
                             f"{deciding.coverage_pct:.1f}%.")
    sentences.append("This is an explanation only: H and every official figure use every month.")
    return sentences


def flood_table(flood):
    columns = [("Forecasts", "forecasts", "{:.0f}"),
               *((f"{evaluate.label(model)} (mm)", f"score_{model}", "{:.2f}") for model in (SHOWN, YARDSTICK)),
               (beat_heading(), "beats_yardstick", "{:.0f}"), ("Band held", "coverage_pct", "{:.1f}%")]
    lines = ["| Months ahead | " + " | ".join(heading for heading, _, _ in columns) + " |",
             "|---|" + "---:|" * len(columns)]
    for row in flood.itertuples(index=False):
        values = row._asdict()
        cells = [span_text(row), *(f"{style.format(values[column])} / {style.format(values[column + '_without_floods'])}"
                                   for _, column, style in columns)]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def build_horizon_report(blocks, flood, horizon):
    shown, yardstick = evaluate.label(SHOWN), evaluate.label(YARDSTICK)
    forecasts_each = {group: len(origins) * config.RELIABLE_BLOCK_MONTHS for group, origins in GROUP_CUTOFFS.items()}
    horizon_months = config.FORECAST_HORIZON_MONTHS
    lines = [
        "# The reliable horizon H", "",
        "Written by `python -m scripts.run_pipeline` from the saved backtest results: do not edit it by hand. Values "
        "are groundwater stored in mm, each an average over a whole district at about 28 km resolution, not a "
        "measurement at a single well.", "",
        f"**H = {horizon} months.** H counts the forecast months, from month 1 on, that passed the rule below without "
        "a gap.", "",
        "## In simple words", "",
        "The monthly forecast was tested on the past, as if it had been made at each cut-off, "
        f"{config.RELIABLE_BLOCK_MONTHS} months ahead at a time. A block of {config.RELIABLE_BLOCK_MONTHS} months counts "
        f"as reliable only if {shown}, the model shown, beat the simple guess (the same month of the year before, called "
        f"{yardstick}) in at least {config.RELIABLE_MIN_DISTRICTS} of {len(config.DISTRICT_NAMES)} districts, and its "
        f"80% range held the real value at least {config.RELIABLE_MIN_COVERAGE_PCT}% of the time, in both groups of past "
        "tests. H ends before the first block that fails.", "",
        " ".join(horizon_sentences(blocks, horizon)), "",
        "## The rule", "",
        f"- The {horizon_months} forecast months are split into blocks of {config.RELIABLE_BLOCK_MONTHS} (months 1–3, "
        f"4–6, …, {horizon_months - config.RELIABLE_BLOCK_MONTHS + 1}–{horizon_months}).",
        f"- A block is reliable only if, on both groups of cut-offs, the {cutoffs_text(CHOOSING)} and the "
        f"{cutoffs_text(REPORTING)} ones, {shown}:",
        f"  - (a) has a lower RMSE (the typical size of a miss in mm; large misses count more) than {yardstick} in at "
        f"least {config.RELIABLE_MIN_DISTRICTS} of the {len(config.DISTRICT_NAMES)} districts (a tie is no win); and",
        f"  - (b) has an 80% band that held the real value at least {config.RELIABLE_MIN_COVERAGE_PCT}% of the time, "
        "all districts, cut-offs and months of the block counted together.",
        "- H is the end of the last reliable block, counting from month 1 without a gap. H can be 0.",
        f"- A district's RMSE in a block comes from only {forecasts_each[CHOOSING]} forecasts on the choosing cut-offs "
        f"and {forecasts_each[REPORTING]} on the reporting ones, so the district counts move with chance.",
        f"- {shown}'s setting was chosen on the choosing cut-offs, which if anything favours it there.", "",
        "## Result per block", "",
        *rule_table(blocks, horizon), "",
        "## Errors per block", "",
        "The score used to choose the settings, per block: each district's RMSE in the block, averaged over the "
        "districts (mm).", "",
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


def write_horizon_report(backtest_csv=config.BACKTEST_CSV, report_path=config.RELIABLE_HORIZON_REPORT):
    backtest = clean.build_backtest_rows(backtest_csv)
    blocks = reliability_blocks(backtest)
    horizon = reliable_horizon(blocks)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(build_horizon_report(blocks, flood_check(backtest), horizon), encoding="utf-8")
    return horizon

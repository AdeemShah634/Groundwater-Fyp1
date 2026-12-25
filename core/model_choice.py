# Compares the three methods and works out H, the number of months the forecast can be trusted.

from core import config, evaluate

MODELS = evaluate.MODELS
CHOOSING = "choosing"
REPORTING = "reporting"
SHOWN, YARDSTICK = config.MODEL_SHOWN, config.RELIABLE_YARDSTICK


def group_summary(rows, name):
    errors = evaluate.district_errors(rows)
    scores = errors.mean()
    mae = evaluate.district_errors(rows, "mae_mm").mean()
    wins = evaluate.wins(errors)
    return {
        "group": name,
        "used_for_tuning": name == CHOOSING,
        "cutoffs": sorted({evaluate.month_text(origin) for origin in rows["origin"]}),
        "districts": len(errors),
        "models": [{"model": model, "score_mm": float(scores[model]), "mae_mm": float(mae[model]),
                    "district_wins": int(wins[model])} for model in MODELS],
    }


def comparison(backtest, accuracy):
    choosing = group_summary(backtest[evaluate.from_tuning_cutoff(backtest)], CHOOSING)
    reported = evaluate.reported_rows(backtest)
    reporting = group_summary(reported, REPORTING)
    rmse = evaluate.middle_district(accuracy, "rmse_mm")
    coverage = evaluate.band_coverage(reported)
    by_year = [{"horizon_year": int(year), "model": model, "median_rmse_mm": float(rmse.at[year, model]),
                "coverage_pct": float(coverage.at[year, model]) if model in coverage.columns else None}
               for year in rmse.index for model in MODELS]
    return {"groups": [choosing, reporting], "by_horizon_year": by_year,
            "reliable_horizon": horizon_answer(reliability_blocks(backtest))}


def cutoff_group(rows):
    return evaluate.from_tuning_cutoff(rows).map({True: CHOOSING, False: REPORTING})


def block_number(horizon_month, block_months):
    return (horizon_month - 1) // block_months + 1


def months_until_first_failure(table, column, block_months):
    blocks = sorted(table["block"].unique())
    groups = table.groupby("block")["group"].nunique()
    if blocks != list(range(1, len(blocks) + 1)) or (groups != len((CHOOSING, REPORTING))).any():
        raise ValueError("The backtest is incomplete: run python -m scripts.run_pipeline --fresh.")
    both = table.groupby("block")[column].all()
    failed = both.index[~both.to_numpy()]
    last_block = failed[0] - 1 if len(failed) else both.index[-1]
    return int(last_block * block_months)


# The H rule: check the forecast in steps of three months. A step passes if ARIMA beats Seasonal naive in at least
# 18 districts and at least 70% of the real values are inside the 80% range, in both groups of test dates.
# H is the last month before the first step that fails.
def reliability_blocks(backtest):
    keys = ["group", "block"]
    rows = backtest[backtest["model"].isin([SHOWN, YARDSTICK])]
    rows = rows.assign(group=cutoff_group(rows),
                       block=block_number(rows["horizon_month"], config.RELIABLE_BLOCK_MONTHS))
    errors = evaluate.error_summary(rows, [*keys, "district_id", "model"]).pivot(
        index=[*keys, "district_id"], columns="model", values="rmse_mm")
    table = (errors[SHOWN] < errors[YARDSTICK]).groupby(level=keys).sum().to_frame("beats_yardstick")
    shown = rows[rows["model"] == SHOWN]
    table["coverage_pct"] = evaluate.error_summary(shown, keys).set_index(keys)["coverage_pct"]
    table["enough_districts"] = table["beats_yardstick"] >= config.RELIABLE_MIN_DISTRICTS
    table["band_holds"] = table["coverage_pct"].round(9) >= config.RELIABLE_MIN_COVERAGE_PCT
    table["reliable"] = table["enough_districts"] & table["band_holds"]
    return table.reset_index()


def reliable_horizon(blocks):
    return months_until_first_failure(blocks, "reliable", config.RELIABLE_BLOCK_MONTHS)


def horizon_answer(blocks):
    return {"horizon_months": reliable_horizon(blocks), "min_districts": config.RELIABLE_MIN_DISTRICTS,
            "min_coverage_pct": config.RELIABLE_MIN_COVERAGE_PCT}

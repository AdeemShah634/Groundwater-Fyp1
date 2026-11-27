"""The backtest: how accurate would each forecasting method have been in the past?

Run from the project root: python -m core.evaluate
This chooses each model's setting, measures accuracy, makes the final forecasts, then writes the result files,
the accuracy report and its charts. python -m core.db stores the results in the database.
"""

import argparse
import datetime
import hashlib
import json
import logging
import time
from concurrent.futures import ProcessPoolExecutor
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

from core import analysis, clean, config, forecast, plots, stress

logger = logging.getLogger(__name__)

# The model shown comes first in every table of the report
MODELS = [config.MODEL_SHOWN, *(model for model in config.FORECAST_MODELS if model != config.MODEL_SHOWN)]
BAND_MODELS = [model for model in MODELS if model in config.MODELS_WITH_BAND]
ERROR_CHART = "part-05-error-by-horizon-year.png"
COVERAGE_CHART = "part-05-band-coverage.png"
EXAMPLE_CHART = "part-05-example-forecast.png"


# --- Cut-off points ---

def to_periods(months):
    """Take months as 'YYYY-MM' text; return them as monthly periods, which can be compared and counted."""
    return [pd.Period(month, freq="M") for month in months]


def check_cutoffs(months):
    """Take the months in the data; stop if the cut-off points would break the no-leakage rule or pass the data's end.

    Every tuning forecast must end before the first reporting forecast begins, so no month helps both to
    choose a setting and to report accuracy. Every forecast also needs real months to be compared with.
    """
    horizon = config.FORECAST_HORIZON_MONTHS
    tuning = to_periods(config.TUNING_ORIGINS)
    reporting = to_periods(config.REPORTING_ORIGINS)
    problems = []
    if max(tuning) + horizon > min(reporting):
        problems.append(f"a tuning forecast runs to {max(tuning) + horizon}, past the first reporting cut-off "
                        f"{min(reporting)}")
    if max(reporting) + horizon > months[-1]:
        problems.append(f"a reporting forecast runs to {max(reporting) + horizon}, past the newest month "
                        f"{months[-1]}")
    if problems:
        raise clean.DataValidationError("Backtest cut-off points: " + "; ".join(problems))


def from_tuning_cutoff(rows):
    """Take backtest rows; return True for each row whose cut-off was used to choose the settings."""
    return rows["origin"].astype(str).str[:7].isin(config.TUNING_ORIGINS)


def horizon_year(horizon_month):
    """Take months ahead (1 to 60); return the horizon year each falls in (1 to 5)."""
    return (horizon_month - 1) // config.MONTHS_PER_YEAR + 1


# --- The backtest ---

def backtest_district(district_id, values, origins, candidates):
    """Take one district's values, the cut-off months and the settings to try; return one row per forecast month.

    At each cut-off a model sees only the months up to it, forecasts the months after it, and each forecast is put
    beside what really happened.
    """
    tables = []
    for origin in to_periods(origins):
        history = values.loc[:origin]
        for model, settings in candidates.items():
            for setting in settings:
                table = forecast.forecast(model, history, setting)
                table["setting"] = forecast.setting_label(model, setting)
                table["origin"] = origin
                table["actual_mm"] = values.reindex(table["month"]).to_numpy()
                tables.append(table)
    return pd.concat(tables, ignore_index=True).rename(columns={"yhat_mm": "predicted_mm"}).assign(
        district_id=district_id)


def error_summary(rows, keys):
    """Take backtest rows and the columns to group by; return each group's RMSE, MAE and band coverage.

    RMSE and MAE are both the typical size of a miss in mm; RMSE counts large misses more heavily.
    Coverage is the share of real values that fell inside the band, and stays empty for a model with no band.
    """
    error = rows["predicted_mm"] - rows["actual_mm"]
    inside_band = rows["actual_mm"].between(rows["lower_mm"], rows["upper_mm"]).astype(float)
    measured = rows.assign(squared_error=error ** 2, absolute_error=error.abs(),
                           inside_band=inside_band.where(rows["lower_mm"].notna()))
    summary = measured.groupby(keys, sort=False).agg(
        rmse_mm=("squared_error", "mean"), mae_mm=("absolute_error", "mean"), coverage_pct=("inside_band", "mean"))
    summary["rmse_mm"] = np.sqrt(summary["rmse_mm"])
    summary["coverage_pct"] = summary["coverage_pct"] * 100
    return summary.reset_index()


def marked_fits(rows, keys):
    """Take forecast rows and the columns to group by; return how many fits per group did not go the standard way.

    Every fit gives one row per horizon month, and all of a fit's rows carry the same mark.
    """
    marked_rows = (~rows["clean_fit"]).groupby([rows[key] for key in keys], sort=False).sum()
    return (marked_rows // config.FORECAST_HORIZON_MONTHS).astype(int).rename("marked_fits")


def tuning_table(tuning_rows):
    """Take the tuning rows of every candidate; return one row per candidate with its average error.

    A candidate's score is its RMSE in each district over every tuning forecast, averaged over the
    districts, so every district counts the same. The lowest score of each model is marked as chosen.
    """
    candidate = ["model", "setting"]
    per_district = error_summary(tuning_rows, [*candidate, "district_id"])
    table = pd.concat([per_district.groupby(candidate, sort=False)["rmse_mm"].mean().rename("mean_rmse_mm"),
                       marked_fits(tuning_rows, candidate)], axis=1).reset_index()
    # idxmin takes the first of equal scores, so exactly one candidate per model is chosen
    table["chosen"] = table.index.isin(table.groupby("model", sort=False)["mean_rmse_mm"].idxmin())
    return table


def chosen_settings(table):
    """Take the tuning table; return {fitted model: its chosen setting}, ready to be given back to the model."""
    by_label = {(model, forecast.setting_label(model, setting)): setting
                for model, settings in forecast.CANDIDATES.items() for setting in settings}
    return {row.model: by_label[row.model, row.setting] for row in table[table["chosen"]].itertuples()
            if row.model in forecast.CANDIDATES}


def keep_chosen(tuning_rows, table):
    """Take the tuning rows of every candidate and the tuning table; return only the chosen candidates' rows."""
    return tuning_rows.merge(table.loc[table["chosen"], ["model", "setting"]], on=["model", "setting"])


def accuracy_rows(backtest):
    """Take the backtest rows; return RMSE, MAE and coverage per district, model and horizon year, sorted.

    Rows from tuning cut-offs are kept apart and marked: those cut-offs chose the settings, so their
    accuracy is not a fair measure and is never the one reported.
    """
    marked = backtest.assign(horizon_year=horizon_year(backtest["horizon_month"]),
                             used_for_tuning=from_tuning_cutoff(backtest))
    rows = error_summary(marked, ["district_id", "model", "horizon_year", "used_for_tuning"])
    return rows.sort_values(["district_id", "model", "horizon_year", "used_for_tuning"],
                            ignore_index=True)[clean.ACCURACY_COLUMNS]


def below_floor(rows, column, lowest):
    """Take forecast rows and each district's lowest real value; return True where a forecast is under it.

    Any amount under counts. Such forecasts are flagged for the map and the report, and are never changed.
    """
    return rows[column] < rows["district_id"].map(lowest)


# --- What the results show ---

def label(model):
    """Take a model's stored name; return the name shown to readers."""
    return config.MODEL_LABELS[model]


def in_words(parts):
    """Take several pieces of text; return them as one list in words, such as 'a, b and c'."""
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + f" and {parts[-1]}"


def years_text(years):
    """Take horizon years; return them in words, such as 'years 2, 3 and 4'."""
    if len(years) == 1:
        return f"year {years[0]}"
    return "years " + ", ".join(str(year) for year in years[:-1]) + f" and {years[-1]}"


def reported_rows(backtest):
    """Take the backtest rows; return those from reporting cut-offs only, each with its horizon year."""
    rows = backtest[~from_tuning_cutoff(backtest)]
    return rows.assign(horizon_year=horizon_year(rows["horizon_month"]))


def middle_district(accuracy, measure):
    """Take the accuracy rows and a measure; return the middle district's value per horizon year and model.

    Only reporting cut-offs count. The middle value (median) is used so that one unusual district cannot
    set the headline figure.
    """
    reported = accuracy[~accuracy["used_for_tuning"]]
    return reported.pivot_table(index="horizon_year", columns="model", values=measure, aggfunc="median")[MODELS]


def district_errors(rows, measure="rmse_mm"):
    """Take backtest rows; return each district's error per model over all of them: one row per district."""
    return error_summary(rows, ["district_id", "model"]).pivot(
        index="district_id", columns="model", values=measure)[MODELS]


def wins(errors):
    """Take one column of errors per model; return how many rows each model wins by having the lowest error."""
    return errors.idxmin(axis=1).value_counts().reindex(MODELS, fill_value=0)


def wins_by_year(accuracy):
    """Take the accuracy rows; return, per horizon year, how many districts each model wins on RMSE."""
    reported = accuracy[~accuracy["used_for_tuning"]]
    errors = reported.pivot(index=["horizon_year", "district_id"], columns="model", values="rmse_mm")[MODELS]
    return errors.groupby(level="horizon_year").apply(wins)


def band_coverage(reported):
    """Take the reported rows; return the share of real values inside each band per horizon year (%).

    One column per model that has a band. All districts and reporting cut-offs are counted together.
    """
    banded = reported[reported["model"].isin(BAND_MODELS)]
    return error_summary(banded, ["horizon_year", "model"]).pivot(
        index="horizon_year", columns="model", values="coverage_pct")[BAND_MODELS].sort_index()


def band_width(forecasts):
    """Take the forecast rows; return the average width of each band per horizon year (mm), one column per model."""
    banded = forecasts[forecasts["model"].isin(BAND_MODELS)]
    width = (banded["upper_mm"] - banded["lower_mm"]).groupby(
        [horizon_year(banded["horizon_month"]).rename("horizon_year"), banded["model"]]).mean()
    return width.unstack()[BAND_MODELS]


def floor_facts(groundwater, forecasts, reported):
    """Take the data and the forecasts; return what they show about the lowest level each district returns to."""
    lowest = stress.lowest_values(groundwater)
    on_floor = stress.on_floor(groundwater["gws_mm"], groundwater["district_id"], lowest)
    flagged = forecasts[forecasts["below_floor"]]
    shown = flagged[flagged["model"] == config.MODEL_SHOWN]
    shortfall = (shown["district_id"].map(lowest) - shown["yhat_mm"]).groupby(shown["district_id"])
    by_district = pd.DataFrame({"months": shortfall.size(), "largest_shortfall_mm": shortfall.max()})
    test_below = below_floor(reported, "predicted_mm", lowest).groupby(reported["model"]).mean() * 100
    return {
        "lowest": lowest,
        "values_on_floor": int(on_floor.sum()),
        "typical_lowest_mm": lowest.median(),
        "districts_sharing_it": int(((lowest - lowest.median()).abs() <= config.FLOOR_MARGIN_MM).sum()),
        "final_months_below": flagged.groupby("model").size().reindex(MODELS, fill_value=0),
        "final_districts_below": flagged.groupby("model")["district_id"].nunique().reindex(MODELS, fill_value=0),
        "shown_by_district": by_district.sort_values(["months", "largest_shortfall_mm"], ascending=False),
        "test_percent_below": test_below.reindex(MODELS),
    }


def without_gap_months(reported, groundwater):
    """Take the reported rows; return them without the months between the two GRACE missions."""
    gap_months = set(groundwater.loc[groundwater["grace_gap"] == 1, "month"])
    return reported[~reported["month"].isin(gap_months)]


def accuracy_verdict(whole):
    """Take each district's whole-horizon RMSE per model; return the one conclusion the numbers allow.

    The sentence is about the model shown, whichever model that is and however it did.
    """
    counts = wins(whole)
    middle = whole.median()
    shown, naive = config.MODEL_SHOWN, config.MODEL_SEASONAL_NAIVE
    rival = counts.drop(shown).idxmax()  # The other model that wins the most districts
    name = label(shown)
    if counts[shown] > counts[rival]:
        verdict = (f"{name}, the model shown, has the lowest error in {counts[shown]} of {len(whole)} districts, "
                   "more than any other model.")
    elif counts[shown] == counts[rival]:
        verdict = (f"{name}, the model shown, and {label(rival)} each have the lowest error in {counts[shown]} of "
                   f"{len(whole)} districts, so this test does not separate them.")
    else:
        verdict = (f"{name}, the model shown, is not the most accurate model in this test. {label(rival)} has the "
                   f"lowest error in {counts[rival]} of {len(whole)} districts, against {counts[shown]} for {name}. "
                   "This must be stated wherever the forecast is shown.")
    if shown != naive and middle[shown] > middle[naive]:
        verdict += (f" In the middle district {name}'s error ({middle[shown]:.1f} mm) is larger than that of "
                    f"simply repeating last year ({middle[naive]:.1f} mm).")
    return verdict


def choice_check(tuning_errors):
    """Take each district's RMSE per model on the choosing cut-offs; return whether they back the model shown."""
    counts = wins(tuning_errors)
    shown = config.MODEL_SHOWN
    best = counts.idxmax()
    if best == shown and counts[shown] > counts.drop(shown).max():
        return (f"On the choosing cut-offs {label(shown)} also has the lowest error in the most districts "
                f"({counts[shown]} of {len(tuning_errors)}), so the same model would have been picked from those "
                "cut-offs alone.")
    return (f"On the choosing cut-offs the model with the lowest error in the most districts is {label(best)} "
            f"({counts[best]} of {len(tuning_errors)}), not {label(shown)} ({counts[shown]}). The choice of "
            f"{label(shown)} therefore rests on the reporting cut-offs only.")


def coverage_verdict(coverage, name):
    """Take one model's band coverage per horizon year and the model's name; return what it says about the band.

    A year counts as falling short only when it is clearly below the promise: the reported forecasts
    overlap, so a difference of a few points is no more than chance would give.
    """
    promised = config.FORECAST_INTERVAL_WIDTH * 100
    slack = config.BAND_COVERAGE_SLACK_POINTS
    short = [year for year, share in coverage.items() if share < promised - slack]
    held = (f"{name}'s band held the real value {coverage.min():.0f}% to {coverage.max():.0f}% of the time, "
            f"against the {promised:.0f}% it promises.")
    if not short:
        return (f"{held} No year falls more than {slack} points short, so the band is about as wide as it should "
                "be: it is not too narrow.")
    where = "every year" if len(short) == len(coverage) else years_text(short)
    return (f"{held} It falls more than {slack} points short in {where}. There the band is too narrow: {name} is "
            "more confident than its record justifies.")


def uncertainty_text(rmse, width, name):
    """Take a model's typical error and its band width per horizon year; return how uncertainty grows, in words.

    The report must say that uncertainty grows with time. It must also say so if the band fails to show it.
    """
    first, last = rmse.index[0], rmse.index[-1]
    error_growth = rmse[last] / rmse[first]
    text = (f"{name}'s typical error in year {last} is {error_growth:.1f} times its error in year {first}, so a "
            f"forecast for year {last} deserves much less trust than one for year {first}.")
    widths = (f"{width[first]:.0f} mm wide on average in year {first} of the new forecast and {width[last]:.0f} mm "
              f"in year {last}")
    if width[last] / width[first] < error_growth:
        return (f"{text} Its band widens less than that: it is {widths}. A band says how often the real value "
                "should fall inside it, not how far outside a miss can land, so the error figures in this report "
                "show how fast the uncertainty grows.")
    return f"{text} Its band widens with it: it is {widths}."


# --- Report ---

def month_text(month):
    """Take a month stored as its first day; return it as 'YYYY-MM' text."""
    return f"{month:%Y-%m}"


def per_model(values, decimals=1):
    """Take one value per model; return them as table cells, the model shown first."""
    return " | ".join(f"{values[model]:.{decimals}f}" for model in MODELS)


def model_headings(models=MODELS):
    """Return the models' names as table headings, the model shown first."""
    return " | ".join(label(model) for model in models)


def tuning_lines(run):
    """Take the run record; return report table rows: every candidate setting and its score."""
    return [f"| {label(row['model'])} | `{row['setting']}` | {row['mean_rmse_mm']:.2f} | {row['marked_fits']} | "
            f"{'**chosen**' if row['chosen'] else ''} |" for row in run["tuning"]]


def district_lines(whole):
    """Take each district's whole-horizon RMSE per model; return report table rows in district order."""
    best = whole.idxmin(axis=1)
    return [f"| {analysis.DISTRICT_BY_ID[district_id]} | {per_model(whole.loc[district_id])} | "
            f"{label(best[district_id])} |" for district_id in whole.index]


def forecast_lines(forecasts, groundwater, lowest):
    """Take the forecast rows; return report rows for the model shown: newest real value, then 1 and 5 years on."""
    shown = forecasts[forecasts["model"] == config.MODEL_SHOWN]
    flagged = shown.groupby("district_id")["below_floor"].any()
    by_horizon = shown.set_index(["district_id", "horizon_month"])
    newest = groundwater[groundwater["month"] == groundwater["month"].max()].set_index("district_id")["gws_mm"]
    lines = []
    for district_id in newest.index:
        cells = [f"{row.yhat_mm:.1f} ({row.lower_mm:.1f} to {row.upper_mm:.1f})"
                 for row in (by_horizon.loc[district_id, config.MONTHS_PER_YEAR],
                             by_horizon.loc[district_id, config.FORECAST_HORIZON_MONTHS])]
        marker = " ‡" if flagged[district_id] else ""
        lines.append(f"| {analysis.DISTRICT_BY_ID[district_id]}{marker} | {newest[district_id]:.1f} | "
                     f"{lowest[district_id]:.1f} | {cells[0]} | {cells[1]} |")
    return lines


def floor_lines(floor):
    """Take the floor facts; return report table rows: each district where the model shown goes under its lowest."""
    return [f"| {analysis.DISTRICT_BY_ID[district_id]} | {row.months:.0f} | {row.largest_shortfall_mm:.2f} | "
            f"{floor['lowest'][district_id]:.2f} |" for district_id, row in floor["shown_by_district"].iterrows()]


def build_report(backtest, accuracy, forecasts, run, groundwater):
    """Take every result; return the accuracy report as Markdown text."""
    reported = reported_rows(backtest)
    rmse = middle_district(accuracy, "rmse_mm")
    mae = middle_district(accuracy, "mae_mm")
    yearly_wins = wins_by_year(accuracy)
    whole = district_errors(reported)
    whole_wins = wins(whole)
    tuning_errors = district_errors(backtest[from_tuning_cutoff(backtest)])
    coverage = band_coverage(reported)
    width = band_width(forecasts)
    floor = floor_facts(groundwater, forecasts, reported)
    gap_free = district_errors(without_gap_months(reported, groundwater))

    shown, horizon = config.MODEL_SHOWN, config.FORECAST_HORIZON_MONTHS
    name = label(shown)
    others = in_words([label(model) for model in MODELS[1:]])
    districts = len(whole)
    first_year, last_year = rmse.index[0], rmse.index[-1]
    trained_until = forecasts["trained_until"].iloc[0]
    one_year_on = forecasts.loc[forecasts["horizon_month"] == config.MONTHS_PER_YEAR, "month"].iloc[0]
    last_month = forecasts["month"].max()
    stored_fits = districts * (len(config.TUNING_ORIGINS) + len(config.REPORTING_ORIGINS) + 1)
    promised = config.FORECAST_INTERVAL_WIDTH * 100
    shown_months_below = floor["final_months_below"][shown]
    shown_districts_below = floor["final_districts_below"][shown]
    largest_shortfall = floor["shown_by_district"]["largest_shortfall_mm"].max() if shown_months_below else 0.0
    return "\n".join([
        "# Part 05 — Forecast accuracy report",
        "",
        "Generated by `python -m core.evaluate`. The tables and conclusions come from the results each time it "
        "runs. Groundwater values are stored water in mm, not depth to the water table. Every value is an average "
        "over a whole district at about 28 km resolution, not a single-well measurement.",
        "",
        "## Summary",
        "",
        f"- **Model shown:** {name}, {config.MODEL_SHOWN_CHOICE}. {others} are kept for comparison "
        "only. The map, graphs and PDF reports use the model shown.",
        f"- **What was tested:** {len(MODELS)} models on {districts} districts. From each of "
        f"{len(config.REPORTING_ORIGINS)} past cut-off months, every model forecast the next {horizon} months "
        f"using only the months up to the cut-off. Each forecast was then compared with what really happened: "
        f"{len(reported) // len(MODELS):,} forecast months per model.",
        f"- **Settings:** chosen on {len(config.TUNING_ORIGINS)} earlier cut-offs only, whose forecasts all end "
        "before the first reported forecast begins. "
        + " ".join(f"{label(model)}: `{run['chosen'][model]}`." for model in BAND_MODELS),
        f"- **Typical error (RMSE in the middle district):** in year {first_year}, "
        + ", ".join(f"{label(model)} {rmse.loc[first_year, model]:.1f} mm" for model in MODELS)
        + f". In year {last_year}, "
        + ", ".join(f"{label(model)} {rmse.loc[last_year, model]:.1f} mm" for model in MODELS) + ".",
        f"- **Which model is most accurate:** over all {horizon} months, the lowest error belongs to "
        + ", ".join(f"{label(model)} in {whole_wins[model]}" for model in MODELS)
        + f" of {districts} districts. {accuracy_verdict(whole)}",
        f"- **The choice of {name}:** it was made after these results had been seen. "
        f"{choice_check(tuning_errors)}",
        f"- **{name}'s {promised:.0f}% band:** it held the real value in {coverage.loc[first_year, shown]:.0f}% of "
        f"months in year {first_year} and {coverage.loc[last_year, shown]:.0f}% in year {last_year}. "
        f"{coverage_verdict(coverage[shown], name)}",
        f"- **Uncertainty grows with time:** {uncertainty_text(rmse[shown], width[shown], name)}",
        f"- **A floor in the data:** {floor['values_on_floor']:,} of {len(groundwater):,} real values lie within "
        f"{config.FLOOR_MARGIN_MM} mm of their district's lowest value. {name}'s new forecast is under a "
        f"district's lowest value in {shown_months_below:,} of {districts * horizon:,} forecast months "
        f"({shown_districts_below} districts), by {largest_shortfall:.2f} mm at most. Those rows are flagged "
        "`below_floor`. No forecast was capped or changed. NASA's documentation states no lower limit for these "
        "values. See \"The floor\" below.",
        "",
        "## What the words mean",
        "",
        "- **Cut-off:** a past month treated as \"today\". The model sees nothing after it.",
        "- **Backtest:** forecasting from past cut-offs and comparing with what really happened afterwards.",
        "- **Horizon year:** how far ahead a forecast looks. Year 1 is months 1 to 12 after the cut-off, year 5 is "
        "months 49 to 60.",
        "- **RMSE and MAE:** two measures of the typical size of a miss, in mm. MAE is the plain average miss. RMSE "
        "counts large misses more heavily, so it is never smaller than MAE. Smaller is better for both.",
        f"- **{promised:.0f}% band:** the range a model gives around its forecast. If the band is honest, the real "
        f"value falls inside it about {promised:.0f} times in 100. **Coverage** is how often it really did.",
        "- **Seasonal-naive:** the simplest possible forecast: every month repeats the same month of the last year "
        "seen. A model that cannot beat it adds nothing.",
        "- **Model shown:** the one model whose forecast users see. The others exist only to test it.",
        "",
        "## How the test was done",
        "",
        "| Cut-offs | Months forecast from them | Used for |",
        "|---|---|---|",
        f"| {', '.join(config.TUNING_ORIGINS)} | {to_periods(config.TUNING_ORIGINS)[0] + 1} to "
        f"{to_periods(config.TUNING_ORIGINS)[-1] + horizon} | Choosing each model's setting. Never reported as "
        "accuracy |",
        f"| {', '.join(config.REPORTING_ORIGINS)} | {to_periods(config.REPORTING_ORIGINS)[0] + 1} to "
        f"{to_periods(config.REPORTING_ORIGINS)[-1] + horizon} | Reporting accuracy. Had no part in choosing a "
        "setting |",
        "",
        "No month is used both to choose a setting and to report accuracy. The candidate settings and the rule for "
        "choosing between them were fixed before any accuracy figure was seen. Accuracy on the first group of "
        "cut-offs is stored with `used_for_tuning = true` and is not reported as accuracy, because those cut-offs "
        "chose the settings.",
        "",
        "## Choosing the settings",
        "",
        "Each candidate's score is its RMSE in each district over every forecast from the first group of cut-offs, "
        "averaged over the districts. The lowest score of each model was chosen.",
        "",
        "| Model | Candidate setting | Score (mm) | Marked fits | |",
        "|---|---|---:|---:|---|",
        *tuning_lines(run),
        "",
        "For ARIMA the setting is the model's order: (p,d,q)(P,D,Q,12). For Prophet the setting says how freely the "
        "trend line may bend. The two yardsticks, seasonal-naive and the normal year, have nothing to choose. A "
        "**marked fit** is one that did not go the standard way: an ARIMA fit that stopped before settling or had to "
        "be started a second way, or a Prophet fit during which Prophet logged a warning, such as falling back on its "
        "second fitting method. Marked fits are kept, not dropped. Of the "
        f"{stored_fits} fits per model behind the stored results, "
        + in_words([f"{run['marked_fits'].get(model, 0)} of {label(model)}'s" for model in BAND_MODELS])
        + " were marked.",
        "",
        "## Accuracy by horizon year",
        "",
        f"The middle district's error across the {districts} districts, from the reporting cut-offs only.",
        "",
        f"| Horizon | RMSE (mm): {model_headings()} | MAE (mm): {model_headings()} |",
        "|---|" + "---:|" * (2 * len(MODELS)),
        *[f"| Year {year} | {per_model(rmse.loc[year])} | {per_model(mae.loc[year])} |" for year in rmse.index],
        f"| All {horizon} months | {per_model(whole.median())} | "
        f"{per_model(district_errors(reported, 'mae_mm').median())} |",
        "",
        f"![Typical forecast error by horizon year](../figures/{ERROR_CHART})",
        "",
        "Districts in which each model has the lowest RMSE:",
        "",
        f"| Horizon | {model_headings()} |",
        "|---|" + "---:|" * len(MODELS),
        *[f"| Year {year} | {per_model(yearly_wins.loc[year], 0)} |" for year in yearly_wins.index],
        f"| All {horizon} months | {per_model(whole_wins, 0)} |",
        "",
        f"**Conclusion:** {accuracy_verdict(whole)}",
        "",
        "## The choice of the model shown",
        "",
        f"{name} is the model shown. {config.MODEL_SHOWN_HISTORY} The table below shows both groups of cut-offs.",
        "",
        "The rule: of ARIMA and Prophet, the model with the lower score on the choosing cut-offs must also score lower "
        "on the reporting cut-offs, and seasonal-naive must not score lower than it on either group. The two "
        "yardsticks are never candidates. Other models tried, and why they were removed: "
        "`docs/reports/forecast-review.md`, section 12.",
        "",
        f"| Cut-offs | Lowest RMSE in (districts): {model_headings()} | Middle district's RMSE over all {horizon} "
        f"months (mm): {model_headings()} |",
        "|---|" + "---:|" * (2 * len(MODELS)),
        f"| Choosing cut-offs ({config.TUNING_ORIGINS[0]} to {config.TUNING_ORIGINS[-1]}) | "
        f"{per_model(wins(tuning_errors), 0)} | {per_model(tuning_errors.median(), 2)} |",
        f"| Reporting cut-offs ({config.REPORTING_ORIGINS[0]} to {config.REPORTING_ORIGINS[-1]}) | "
        f"{per_model(whole_wins, 0)} | {per_model(whole.median(), 2)} |",
        "",
        f"{choice_check(tuning_errors)} The choosing cut-offs are not a perfect check either: each model's setting "
        "was tuned on them. This table does not change the decision. It shows what the decision rests on.",
        "",
        f"## The {promised:.0f}% bands",
        "",
        "Share of real values inside each model's band, over all districts and reporting cut-offs together, and "
        "the average width of the band in the new forecast.",
        "",
        f"| Horizon | Inside the band (%): {model_headings(BAND_MODELS)} | Band width (mm): "
        f"{model_headings(BAND_MODELS)} |",
        "|---|" + "---:|" * (2 * len(BAND_MODELS)),
        *[f"| Year {year} | " + " | ".join(f"{coverage.loc[year, model]:.1f}" for model in BAND_MODELS) + " | "
          + " | ".join(f"{width.loc[year, model]:.1f}" for model in BAND_MODELS) + " |" for year in coverage.index],
        "",
        *[f"- {coverage_verdict(coverage[model], label(model))}" for model in BAND_MODELS],
        "",
        "Seasonal-naive gives no band.",
        "",
        f"![Share of real values inside {name}'s band](../figures/{COVERAGE_CHART})",
        "",
        "## Accuracy by district",
        "",
        f"RMSE in mm over all {horizon} months of every reported forecast.",
        "",
        f"| District | {model_headings()} | Lowest error |",
        "|---|" + "---:|" * len(MODELS) + "---|",
        *district_lines(whole),
        "",
        "## The forecast",
        "",
        f"{name}'s forecast from all the data to {month_text(trained_until)}, with its {promised:.0f}% band in "
        "brackets. All values are mm of stored water.",
        "",
        f"| District | Real value, {month_text(trained_until)} | Lowest value in the record | Forecast, "
        f"{month_text(one_year_on)} | Forecast, {month_text(last_month)} |",
        "|---|---:|---:|---:|---:|",
        *forecast_lines(forecasts, groundwater, floor["lowest"]),
        "",
        "‡ The forecast is under the district's lowest real value in at least one month. Those months are flagged "
        "`below_floor` in the `forecasts` table.",
        "",
        f"![Real values and {name}'s forecasts for {config.EXAMPLE_DISTRICT}](../figures/{EXAMPLE_CHART})",
        "",
        f"{config.EXAMPLE_DISTRICT} was named as the example before any result was seen, because it is the "
        "provincial capital. It was not picked for how its forecast looks.",
        "",
        "## The floor",
        "",
        f"Each district has a lowest level that it returns to and stays on. {floor['values_on_floor']:,} of "
        f"{len(groundwater):,} real values lie within {config.FLOOR_MARGIN_MM} mm of their district's lowest value. "
        f"In {floor['districts_sharing_it']} districts that lowest value is within {config.FLOOR_MARGIN_MM} mm of "
        f"{floor['typical_lowest_mm']:.2f} mm, the middle district's lowest value.",
        "",
        "### What NASA's documentation says",
        "",
        "**No lower limit for `GWS_tavg` is stated** in any NASA document that could be read for this project "
        "(checked on 15 November 2026).",
        "",
        "- The README for NASA GLDAS Version 2 data products (revised 13 August 2025) lists `GWS_tavg` as ground "
        "water storage in mm (page 20). It gives the formula GWS = TWS - root-zone soil moisture - snow water "
        "equivalent - canopy interception, and says the model simulates shallow groundwater (page 25). Its 34 "
        "pages contain no minimum, valid range or lower limit for it.",
        "- NASA's GLDAS FAQ page says nothing on the subject.",
        "- NASA's ARSET training slides of April 2026 say the model behind GLDAS-2.2 was run with the depth to "
        "bedrock increased by 3 m. They list two key limitations: the model has no groundwater pumping and no "
        "confined aquifers.",
        "- Getirana and others (2020), written with NASA scientists, describe the model as holding water in the "
        "ground only down to the bedrock. They report that the bedrock depth has to be raised above its default "
        "so that groundwater storage can fall far enough in exceptional droughts, and that they raised it by 3 m.",
        "- The Earth Engine catalogue lists a range of 77.0 to 3,599.0 mm for `GWS_tavg` over the whole globe (both "
        "figures are starred there), so the level seen here is not a global minimum.",
        "- Li and others (2019), the paper NASA cites for this product, could not be read: the publisher refuses "
        "automated access.",
        "",
        "A store that reaches only down to the bedrock can be emptied, which would give each place a lowest level. "
        "The floor seen in the values fits that. This reading is the project's own inference: NASA does not state "
        "it and gives no value.",
        "",
        "### Forecasts under the floor",
        "",
        "A model can forecast a value lower than any the district has ever had. **No forecast was capped or "
        "changed.** Every forecast row carries a `below_floor` flag in the `forecasts` table, true when the "
        "forecast is any amount under the district's lowest real value, so the map and reports can mark it.",
        "",
        "| Model | New forecast: months flagged `below_floor` | Districts affected | Backtest: forecast months "
        "under the district's lowest value (%) |",
        "|---|---:|---:|---:|",
        *[f"| {label(model)} | {floor['final_months_below'][model]:,} | {floor['final_districts_below'][model]} | "
          f"{floor['test_percent_below'][model]:.1f} |" for model in MODELS],
        "",
        f"Districts where {name}'s new forecast is flagged:",
        "",
        "| District | Months flagged | Largest shortfall (mm) | Lowest real value (mm) |",
        "|---|---:|---:|---:|",
        *(floor_lines(floor) or ["| None | 0 | | |"]),
        "",
        "## Checks",
        "",
        "**GRACE gap months.** The months between the two GRACE missions come from the model alone. Leaving them "
        "out of the comparison changes the middle district's whole-horizon RMSE as follows.",
        "",
        f"| | {model_headings()} |",
        "|---|" + "---:|" * len(MODELS),
        f"| All forecast months | {per_model(whole.median(), 2)} |",
        f"| Without the gap months | {per_model(gap_free.median(), 2)} |",
        "",
        "## Limitations",
        "",
        f"- **The model shown was chosen with the reporting results in view.** {name}'s reported accuracy is "
        "therefore that of the winner. The choosing cut-offs are not independent evidence either: they chose "
        "every model's setting.",
        f"- **Five cut-offs, all in May, and their forecasts overlap.** The {len(config.REPORTING_ORIGINS)} "
        "reported forecasts cover many of the same months, so they are not independent tests. The figures show "
        "how the models did over one stretch of history, not how they must do in future.",
        "- **Districts are not independent.** Neighbouring districts rise and fall together (Part 4), so a count "
        f"of {districts} districts overstates how much separate evidence there is.",
        "- **Settings were chosen on shorter histories** (6 to 9 years) than the ones they are then used on (14 "
        "to 23 years). This is the price of keeping the two groups of cut-offs apart.",
        "- **The floor.** The values have a lowest level per district. NASA's documentation states no lower limit, "
        "so what the floor is remains an inference. Forecasts under it are flagged, not corrected, and have no "
        "counterpart in the data.",
        "- **The groundwater model has no pumping in it** (Part 4's trend report, and NASA's own list of "
        "limitations). A forecast continues the model's past behaviour. It cannot know about new tubewells, new "
        "policy or an unusually wet or dry year.",
        "- **GRACE months missing during 2011-2017** for battery management are not marked in the data, so their "
        "effect cannot be checked the way the gap between missions was.",
        f"- **Newest month.** {month_text(trained_until)} cannot be proven complete with the v2 files and is "
        "included.",
        "",
        "## Sources",
        "",
        "- README for NASA GLDAS Version 2 Data Products: "
        "https://hydro1.gesdisc.eosdis.nasa.gov/data/GLDAS/GLDAS_CLSM025_DA1_D.2.2/doc/README_GLDAS2.pdf",
        "- NASA LDAS, GLDAS frequently asked questions: https://ldas.gsfc.nasa.gov/faq/gldas",
        "- NASA ARSET, Monitoring Groundwater Changes for Water Resources Management, Part 2 slides (April 2026): "
        "https://d3vpnmsr9g81nw.cloudfront.net/s3fs-public/2026-04/ARSET-Groundwater2026-Part2-slides_sgm_mr2_MM.pdf",
        "- Getirana and others (2020), GRACE improves seasonal groundwater forecast initialization over the U.S., "
        "Journal of Hydrometeorology: https://pmc.ncbi.nlm.nih.gov/articles/PMC7473395",
        "- Earth Engine Data Catalog, GLDAS-2.2: "
        "https://developers.google.com/earth-engine/datasets/catalog/NASA_GLDAS_V022_CLSM_G025_DA1D",
        "- Li and others (2019), Global GRACE data assimilation for groundwater and drought monitoring, Water "
        "Resources Research 55(9) (not readable): https://doi.org/10.1029/2018WR024618",
        "",
        f"Data source: {config.SOURCE_LINE.removeprefix('Source: ')}.",
        "",
    ])


def save_charts(backtest, accuracy, forecasts, groundwater, figures_dir):
    """Take the results; save the report's three charts into figures_dir."""
    reported = reported_rows(backtest)
    districts = accuracy["district_id"].nunique()
    shown = config.MODEL_SHOWN
    note = "Each value is an average over a whole district, not a single-well measurement."
    plots.save_chart(plots.horizon_lines(
        middle_district(accuracy, "rmse_mm"), "Forecast error grows with the horizon",
        f"Typical miss (RMSE) in the middle district of {districts}, from {len(config.REPORTING_ORIGINS)} past "
        "cut-offs. Lower is better.", "RMSE (mm of stored water)", note), Path(figures_dir) / ERROR_CHART)
    plots.save_chart(plots.coverage_bars(
        band_coverage(reported)[shown], shown, f"How often the real value fell inside {label(shown)}'s band",
        f"All {districts} districts and {len(config.REPORTING_ORIGINS)} past cut-offs together.", note),
        Path(figures_dir) / COVERAGE_CHART)

    district_id = clean.district_ids()[config.EXAMPLE_DISTRICT]

    def by_month(rows, columns):
        return rows.assign(month=pd.to_datetime(rows["month"])).set_index("month")[columns]

    actual = by_month(groundwater[groundwater["district_id"] == district_id], "gws_mm")
    test = reported[(reported["district_id"] == district_id) & (reported["model"] == shown)
                    & (reported["origin"] == reported["origin"].max())]
    final = forecasts[(forecasts["district_id"] == district_id) & (forecasts["model"] == shown)]
    plots.save_chart(plots.forecast_example(
        actual, by_month(test, "predicted_mm"), by_month(final, ["yhat_mm", "lower_mm", "upper_mm"]), shown,
        f"{config.EXAMPLE_DISTRICT}: real groundwater storage and {label(shown)}'s forecasts",
        "The dashed line is a test: a forecast made from older data, to compare with what really happened.", note),
        Path(figures_dir) / EXAMPLE_CHART)


def write_report(combined_csv, backtest_csv, accuracy_csv, forecast_csv, run_file, report_path, figures_dir):
    """Read the saved results; write the accuracy report and its charts. Returns the report."""
    groundwater, _ = clean.split_combined(combined_csv)
    backtest = clean.build_backtest_rows(backtest_csv)
    accuracy = clean.build_accuracy_rows(accuracy_csv)
    forecasts = clean.build_forecast_rows(forecast_csv, run_file)
    save_charts(backtest, accuracy, forecasts, groundwater, figures_dir)
    report = build_report(backtest, accuracy, forecasts, clean.read_forecast_run(run_file), groundwater)
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    # A fixed line ending gives byte-identical output on every computer.
    Path(report_path).write_text(report, encoding="utf-8", newline="\n")
    return report


# --- Skipping work that is already done ---

def input_matrix(combined_csv=config.COMBINED_CSV):
    """Take the combined file; return the groundwater: one row per district and one column per month."""
    groundwater, _ = clean.split_combined(combined_csv)
    return forecast.monthly_values(groundwater)


def input_fingerprint(matrix):
    """Take every district's values; return one fingerprint of everything the results depend on.

    That is the data, the settings, the versions of the two forecasting libraries, and the forecasting code
    itself. If the fingerprint matches the one saved with the results, nothing has changed and the slow
    fitting can be skipped.
    """
    settings = (config.FORECAST_HORIZON_MONTHS, config.FORECAST_INTERVAL_WIDTH, config.FORECAST_MODELS,
                config.TUNING_ORIGINS, config.REPORTING_ORIGINS, config.PROPHET_CHANGEPOINT_PRIOR_SCALES,
                config.ARIMA_CANDIDATES, config.ARIMA_MAX_ITERATIONS, config.FORECAST_RANDOM_SEED)
    parts = [matrix.to_csv(lineterminator="\n"), repr(settings),
             metadata.version("prophet"),
             metadata.version("statsmodels"), Path(forecast.__file__).read_text(encoding="utf-8"),
             Path(__file__).read_text(encoding="utf-8")]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def results_are_current(fingerprint, run_file, result_files):
    """Take a fingerprint and the saved files; return True if they exist and were made from the same inputs."""
    if not all(Path(path).exists() for path in (run_file, *result_files)):
        return False
    return json.loads(Path(run_file).read_text(encoding="utf-8"))["fingerprint"] == fingerprint


# --- Run everything ---

def compute_results(pool, matrix):
    """Take a pool of workers and every district's values; return (backtest, accuracy, forecasts, tuning table).

    1. Every candidate setting is tried on the tuning cut-offs, and the best one per model is chosen.
    2. Only the chosen settings are run on the reporting cut-offs, which had no part in the choice.
    3. The same chosen settings make the final forecast from the whole record. Each forecast that is under its
       district's lowest real value is flagged; none is changed.
    """
    tuning_rows = forecast.map_districts(pool, backtest_district, matrix, config.TUNING_ORIGINS,
                                         forecast.CANDIDATES, label="Choosing settings")
    table = tuning_table(tuning_rows)
    chosen = chosen_settings(table)
    reporting_rows = forecast.map_districts(pool, backtest_district, matrix, config.REPORTING_ORIGINS,
                                            {model: (setting,) for model, setting in chosen.items()},
                                            label="Measuring accuracy")
    forecasts = forecast.forecast_all_districts(pool, matrix, chosen)
    forecasts["below_floor"] = below_floor(forecasts, "yhat_mm", matrix.min(axis=1))
    backtest = pd.concat([keep_chosen(tuning_rows, table), reporting_rows]).sort_values(
        ["district_id", "model", "origin", "month"], ignore_index=True)
    return backtest, accuracy_rows(backtest), forecasts, table


def save_results(backtest, accuracy, forecasts, table, fingerprint, backtest_csv, accuracy_csv, forecast_csv,
                 run_file):
    """Take every result; write the three result files and the record of the run."""
    Path(backtest_csv).parent.mkdir(parents=True, exist_ok=True)
    month_text_columns = {"month": backtest["month"].astype(str), "origin": backtest["origin"].astype(str)}
    # A fixed line ending gives byte-identical output on every computer.
    backtest.assign(**month_text_columns)[clean.BACKTEST_COLUMNS].to_csv(
        backtest_csv, index=False, lineterminator="\n")
    accuracy.to_csv(accuracy_csv, index=False, lineterminator="\n")
    forecasts.assign(month=forecasts["month"].astype(str), trained_until=forecasts["trained_until"].astype(str))[
        clean.FORECAST_FILE_COLUMNS].to_csv(forecast_csv, index=False, lineterminator="\n")
    run_record = {
        "fingerprint": fingerprint,
        "run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "chosen": dict(table.loc[table["chosen"], ["model", "setting"]].to_numpy()),
        "tuning": table.to_dict("records"),
        "marked_fits": marked_fits(pd.concat([backtest, forecasts]), ["model"]).to_dict(),
    }
    Path(run_file).write_text(json.dumps(run_record, indent=2) + "\n", encoding="utf-8", newline="\n")


def run_forecasting(combined_csv=config.COMBINED_CSV, backtest_csv=config.BACKTEST_CSV,
                    accuracy_csv=config.ACCURACY_CSV, forecast_csv=config.FORECAST_CSV,
                    run_file=config.FORECAST_RUN_FILE, report_path=config.ACCURACY_REPORT,
                    figures_dir=config.FIGURES_DIR, force=False):
    """Make the result files unless they are up to date, then write the report. Returns True if the models ran."""
    matrix = input_matrix(combined_csv)
    check_cutoffs(matrix.columns)
    fingerprint = input_fingerprint(matrix)
    ran = force or not results_are_current(fingerprint, run_file, (backtest_csv, accuracy_csv, forecast_csv))
    if ran:
        with ProcessPoolExecutor(max_workers=config.FORECAST_WORKERS) as pool:
            backtest, accuracy, forecasts, table = compute_results(pool, matrix)
        save_results(backtest, accuracy, forecasts, table, fingerprint, backtest_csv, accuracy_csv, forecast_csv,
                     run_file)
    else:
        logger.info("Data, settings and code are unchanged, so the saved results were kept.")
    write_report(combined_csv, backtest_csv, accuracy_csv, forecast_csv, run_file, report_path, figures_dir)
    return ran


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backtest the forecasting models and make the final forecasts.")
    parser.add_argument("--force", action="store_true", help="redo the fitting even if nothing has changed")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    run_forecasting(force=arguments.force)
    logger.info("Wrote the report to %s", config.ACCURACY_REPORT)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

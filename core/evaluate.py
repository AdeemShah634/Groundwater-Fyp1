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

from core import analysis, clean, config, forecast, plots

logger = logging.getLogger(__name__)

MODELS = list(config.FORECAST_MODELS)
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

    At each cut-off a model sees only the months up to it, forecasts the months after it, and each
    forecast is put beside what really happened.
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
    """Take the tuning table; return {model: its chosen setting}, ready to be given back to the model."""
    by_label = {(model, forecast.setting_label(model, setting)): setting
                for model, settings in forecast.CANDIDATES.items() for setting in settings}
    return {row.model: by_label[row.model, row.setting] for row in table[table["chosen"]].itertuples()}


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


# --- What the results show (reporting cut-offs only) ---

def reported_rows(backtest):
    """Take the backtest rows; return those from reporting cut-offs only, each with its horizon year."""
    rows = backtest[~from_tuning_cutoff(backtest)]
    return rows.assign(horizon_year=horizon_year(rows["horizon_month"]))


def middle_district(accuracy, measure):
    """Take the accuracy rows and a measure; return the middle district's value per horizon year and model.

    The middle value (median) is used so that one unusual district cannot set the headline figure.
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
    """Take the reported rows; return the share of real values inside Prophet's band per horizon year (%)."""
    prophet = reported[reported["model"] == config.MODEL_PROPHET]
    return error_summary(prophet, ["horizon_year"]).set_index("horizon_year")["coverage_pct"].sort_index()


def band_width(forecasts):
    """Take the forecast rows; return the average width of Prophet's band per horizon year (mm)."""
    prophet = forecasts[forecasts["model"] == config.MODEL_PROPHET]
    return (prophet["upper_mm"] - prophet["lower_mm"]).groupby(horizon_year(prophet["horizon_month"])).mean()


def below_floor(rows, column, lowest):
    """Take forecast rows and each district's lowest real value; return True where a forecast is below it."""
    return rows[column] < rows["district_id"].map(lowest) - config.FLOOR_MARGIN_MM


def floor_facts(groundwater, forecasts, reported):
    """Take the data and the forecasts; return what they show about the lowest level each district returns to."""
    lowest = groundwater.groupby("district_id")["gws_mm"].min()
    on_floor = groundwater["gws_mm"] - groundwater["district_id"].map(lowest) <= config.FLOOR_MARGIN_MM
    final_below = forecasts[below_floor(forecasts, "yhat_mm", lowest)]
    test_below = below_floor(reported, "predicted_mm", lowest).groupby(reported["model"]).mean() * 100
    return {
        "lowest": lowest,
        "values_on_floor": int(on_floor.sum()),
        "typical_lowest_mm": lowest.median(),
        "districts_sharing_it": int(((lowest - lowest.median()).abs() <= config.FLOOR_MARGIN_MM).sum()),
        "final_months_below": final_below.groupby("model").size().reindex(MODELS, fill_value=0),
        "final_districts_below": final_below.groupby("model")["district_id"].nunique().reindex(MODELS, fill_value=0),
        "test_percent_below": test_below.reindex(MODELS),
    }


def without_gap_months(reported, groundwater):
    """Take the reported rows; return them without the months between the two GRACE missions."""
    gap_months = set(groundwater.loc[groundwater["grace_gap"] == 1, "month"])
    return reported[~reported["month"].isin(gap_months)]


def accuracy_verdict(whole):
    """Take each district's whole-horizon RMSE per model; return the one conclusion the numbers allow."""
    counts = wins(whole)
    middle = whole.median()
    prophet, naive = config.MODEL_PROPHET, config.MODEL_SEASONAL_NAIVE
    leader = counts.drop(prophet).idxmax()  # The comparison model that wins the most districts
    if counts[prophet] > counts[leader]:
        verdict = (f"Prophet has the lowest error in {counts[prophet]} of {len(whole)} districts, more than either "
                   "comparison model.")
    elif counts[prophet] == counts[leader]:
        verdict = (f"Prophet and {config.MODEL_LABELS[leader]} each have the lowest error in {counts[prophet]} of "
                   f"{len(whole)} districts, so this test does not separate them.")
    else:
        verdict = (f"Prophet is not the most accurate model in this test. {config.MODEL_LABELS[leader]} has the "
                   f"lowest error in {counts[leader]} of {len(whole)} districts, against {counts[prophet]} for "
                   "Prophet. Prophet remains the forecast that is shown, as the approved proposal specifies, so "
                   "this result must be stated wherever the forecast is shown.")
    if middle[prophet] > middle[naive]:
        verdict += (f" In the middle district Prophet's error ({middle[prophet]:.1f} mm) is larger than that of "
                    f"simply repeating last year ({middle[naive]:.1f} mm).")
    return verdict


def years_text(years):
    """Take horizon years; return them in words, such as 'years 2, 3 and 4'."""
    if len(years) == 1:
        return f"year {years[0]}"
    return "years " + ", ".join(str(year) for year in years[:-1]) + f" and {years[-1]}"


def coverage_verdict(coverage):
    """Take the band's coverage per horizon year; return what it says about the band, in words."""
    promised = config.PROPHET_INTERVAL_WIDTH * 100
    short = [year for year, share in coverage.items() if share < promised]
    enough = [year for year in coverage.index if year not in short]
    too_narrow = "the band is too narrow: Prophet is more confident than its record justifies"
    if not short:
        return (f"In every horizon year the band held the real value at least as often as the {promised:.0f}% it "
                "promises.")
    if not enough:
        return (f"In every horizon year the band held the real value less often than the {promised:.0f}% it "
                f"promises, so {too_narrow}.")
    return (f"The band held the real value at least as often as the {promised:.0f}% it promises in "
            f"{years_text(enough)}, but less often in {years_text(short)}. There {too_narrow}.")


def uncertainty_text(prophet_rmse, width):
    """Take Prophet's typical error and its band width per horizon year; return how uncertainty grows, in words.

    The report must say that uncertainty grows with time. It must also say so if the band fails to show it.
    """
    first, last = prophet_rmse.index[0], prophet_rmse.index[-1]
    error_growth = prophet_rmse[last] / prophet_rmse[first]
    text = (f"Prophet's typical error in year {last} is {error_growth:.1f} times its error in year {first}, so a "
            f"forecast for year {last} deserves much less trust than one for year {first}.")
    widths = f"{width[first]:.0f} mm wide on average in year {first} of the new forecast and {width[last]:.0f} mm " \
             f"in year {last}"
    if width[last] / width[first] < error_growth:
        return (f"{text} Prophet's band does not keep pace with this: it is {widths}. The error figures in this "
                "report, not the band, show how fast the uncertainty grows.")
    return f"{text} Prophet's band widens with it: it is {widths}."


# --- Report ---

def label(model):
    """Take a model's stored name; return the name shown to readers."""
    return config.MODEL_LABELS[model]


def month_text(month):
    """Take a month stored as its first day; return it as 'YYYY-MM' text."""
    return f"{month:%Y-%m}"


def per_model(values, decimals=1):
    """Take one value per model; return them as table cells in the fixed model order."""
    return " | ".join(f"{values[model]:.{decimals}f}" for model in MODELS)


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
    """Take Prophet's forecast; return report table rows: newest real value, then 1 and 5 years ahead."""
    prophet = forecasts[forecasts["model"] == config.MODEL_PROPHET].set_index(["district_id", "horizon_month"])
    newest = groundwater[groundwater["month"] == groundwater["month"].max()].set_index("district_id")["gws_mm"]
    goes_below = below_floor(prophet.reset_index(), "yhat_mm", lowest).groupby(
        prophet.index.get_level_values("district_id")).any()
    lines = []
    for district_id in newest.index:
        cells = [f"{row.yhat_mm:.1f} ({row.lower_mm:.1f} to {row.upper_mm:.1f})"
                 for row in (prophet.loc[district_id, config.MONTHS_PER_YEAR],
                             prophet.loc[district_id, config.FORECAST_HORIZON_MONTHS])]
        marker = " ‡" if goes_below[district_id] else ""
        lines.append(f"| {analysis.DISTRICT_BY_ID[district_id]}{marker} | {newest[district_id]:.1f} | "
                     f"{lowest[district_id]:.1f} | {cells[0]} | {cells[1]} |")
    return lines


def build_report(backtest, accuracy, forecasts, run, groundwater):
    """Take every result; return the accuracy report as Markdown text."""
    reported = reported_rows(backtest)
    rmse = middle_district(accuracy, "rmse_mm")
    mae = middle_district(accuracy, "mae_mm")
    yearly_wins = wins_by_year(accuracy)
    whole = district_errors(reported)
    whole_wins = wins(whole)
    coverage = band_coverage(reported)
    width = band_width(forecasts)
    floor = floor_facts(groundwater, forecasts, reported)
    gap_free = district_errors(without_gap_months(reported, groundwater))

    prophet, horizon = config.MODEL_PROPHET, config.FORECAST_HORIZON_MONTHS
    districts = len(whole)
    first_year, last_year = rmse.index[0], rmse.index[-1]
    trained_until = forecasts["trained_until"].iloc[0]
    one_year_on = forecasts.loc[forecasts["horizon_month"] == config.MONTHS_PER_YEAR, "month"].iloc[0]
    last_month = forecasts["month"].max()
    stored_fits = districts * (len(config.TUNING_ORIGINS) + len(config.REPORTING_ORIGINS) + 1)
    promised = config.PROPHET_INTERVAL_WIDTH * 100
    return "\n".join([
        "# Part 05 — Forecast accuracy report",
        "",
        "Generated by `python -m core.evaluate`. The tables and conclusions come from the results each time it "
        "runs. Groundwater values are stored water in mm, not depth to the water table. Every value is an average "
        "over a whole district at about 28 km resolution, not a single-well measurement.",
        "",
        "## Summary",
        "",
        f"- **What was tested:** three models on {districts} districts. From each of "
        f"{len(config.REPORTING_ORIGINS)} past cut-off months, every model forecast the next {horizon} months "
        f"using only the months up to the cut-off. Each forecast was then compared with what really happened: "
        f"{len(reported) // len(MODELS):,} forecast months per model.",
        f"- **Settings:** chosen on {len(config.TUNING_ORIGINS)} earlier cut-offs only, whose forecasts all end "
        f"before the first reported forecast begins. Prophet: `{run['chosen'][prophet]}`. ARIMA: "
        f"`{run['chosen'][config.MODEL_ARIMA]}`.",
        f"- **Typical error (RMSE in the middle district):** in year {first_year}, "
        + ", ".join(f"{label(model)} {rmse.loc[first_year, model]:.1f} mm" for model in MODELS)
        + f". In year {last_year}, "
        + ", ".join(f"{label(model)} {rmse.loc[last_year, model]:.1f} mm" for model in MODELS) + ".",
        f"- **Which model is most accurate:** over all {horizon} months, the lowest error belongs to "
        + ", ".join(f"{label(model)} in {whole_wins[model]}" for model in MODELS)
        + f" of {districts} districts. {accuracy_verdict(whole)}",
        f"- **Prophet's {promised:.0f}% band:** it held the real value in {coverage[first_year]:.0f}% of months in "
        f"year {first_year} and {coverage[last_year]:.0f}% in year {last_year}. {coverage_verdict(coverage)}",
        f"- **Uncertainty grows with time:** {uncertainty_text(rmse[prophet], width)}",
        f"- **A floor in the data:** {floor['values_on_floor']:,} of {len(groundwater):,} real values lie within "
        f"{config.FLOOR_MARGIN_MM} mm of their district's lowest value. Prophet's new forecast goes below that "
        f"lowest value in {floor['final_months_below'][prophet]:,} of {districts * horizon:,} forecast months "
        f"({floor['final_districts_below'][prophet]} districts). See \"The floor\" below.",
        "",
        "## What the words mean",
        "",
        "- **Cut-off:** a past month treated as \"today\". The model sees nothing after it.",
        "- **Backtest:** forecasting from past cut-offs and comparing with what really happened afterwards.",
        "- **Horizon year:** how far ahead a forecast looks. Year 1 is months 1 to 12 after the cut-off, year 5 is "
        "months 49 to 60.",
        "- **RMSE and MAE:** two measures of the typical size of a miss, in mm. MAE is the plain average miss. RMSE "
        "counts large misses more heavily, so it is never smaller than MAE. Smaller is better for both.",
        f"- **{promised:.0f}% band:** the range Prophet gives around its forecast. If the band is honest, the real "
        f"value falls inside it about {promised:.0f} times in 100. **Coverage** is how often it really did.",
        "- **Seasonal-naive:** the simplest possible forecast: every month repeats the same month of the last year "
        "seen. A model that cannot beat it adds nothing.",
        "",
        "## How the test was done",
        "",
        "| Cut-offs | Months forecast from them | Used for |",
        "|---|---|---|",
        f"| {', '.join(config.TUNING_ORIGINS)} | {to_periods(config.TUNING_ORIGINS)[0] + 1} to "
        f"{to_periods(config.TUNING_ORIGINS)[-1] + horizon} | Choosing each model's setting. Never reported as "
        "accuracy |",
        f"| {', '.join(config.REPORTING_ORIGINS)} | {to_periods(config.REPORTING_ORIGINS)[0] + 1} to "
        f"{to_periods(config.REPORTING_ORIGINS)[-1] + horizon} | Reporting accuracy. Had no part in any choice |",
        "",
        "No month is used both to choose a setting and to report accuracy. The candidate settings and the rule for "
        "choosing between them were fixed before any accuracy figure was seen. Accuracy on the first group of "
        "cut-offs is stored with `used_for_tuning = true` and is not reported here, because those cut-offs chose "
        "the settings.",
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
        "For Prophet the setting says how freely the trend line may bend. For ARIMA it is the model's order: "
        "(p,d,q)(P,D,Q,12). Seasonal-naive has nothing to choose. A **marked fit** is one that did not go the "
        "standard way: an ARIMA fit that stopped before settling or had to be started a second way, or a Prophet "
        "fit during which Prophet logged a warning, such as falling back on its second fitting method. Marked fits "
        f"are kept, not dropped. Of the {stored_fits} fits per model behind the stored results, "
        + " and ".join(f"{run['marked_fits'].get(model, 0)} of {label(model)}'s" for model in MODELS[:2])
        + " were marked.",
        "",
        "## Accuracy by horizon year",
        "",
        f"The middle district's error across the {districts} districts, from the reporting cut-offs only.",
        "",
        "| Horizon | RMSE (mm): " + " | ".join(label(model) for model in MODELS) + " | MAE (mm): "
        + " | ".join(label(model) for model in MODELS) + " |",
        "|---|" + "---:|" * (2 * len(MODELS)),
        *[f"| Year {year} | {per_model(rmse.loc[year])} | {per_model(mae.loc[year])} |" for year in rmse.index],
        f"| All {horizon} months | {per_model(whole.median())} | "
        f"{per_model(district_errors(reported, 'mae_mm').median())} |",
        "",
        f"![Typical forecast error by horizon year](../figures/{ERROR_CHART})",
        "",
        "Districts in which each model has the lowest RMSE:",
        "",
        "| Horizon | " + " | ".join(label(model) for model in MODELS) + " |",
        "|---|" + "---:|" * len(MODELS),
        *[f"| Year {year} | {per_model(yearly_wins.loc[year], 0)} |" for year in yearly_wins.index],
        f"| All {horizon} months | {per_model(whole_wins, 0)} |",
        "",
        f"**Conclusion:** {accuracy_verdict(whole)}",
        "",
        f"## Prophet's {promised:.0f}% band",
        "",
        "| Horizon | Real values inside the band (%) | Average band width in the new forecast (mm) |",
        "|---|---:|---:|",
        *[f"| Year {year} | {coverage[year]:.1f} | {width[year]:.1f} |" for year in coverage.index],
        "",
        f"{coverage_verdict(coverage)} Coverage is counted over all districts and reporting cut-offs together.",
        "",
        f"![Share of real values inside Prophet's band](../figures/{COVERAGE_CHART})",
        "",
        "## Accuracy by district",
        "",
        f"RMSE in mm over all {horizon} months of every reported forecast.",
        "",
        "| District | " + " | ".join(label(model) for model in MODELS) + " | Lowest error |",
        "|---|" + "---:|" * len(MODELS) + "---|",
        *district_lines(whole),
        "",
        "## The forecast",
        "",
        f"Prophet's forecast from all the data to {month_text(trained_until)}, with its {promised:.0f}% band in "
        "brackets. All values are mm of stored water.",
        "",
        f"| District | Real value, {month_text(trained_until)} | Lowest value in the record | Forecast, "
        f"{month_text(one_year_on)} | Forecast, {month_text(last_month)} |",
        "|---|---:|---:|---:|---:|",
        *forecast_lines(forecasts, groundwater, floor["lowest"]),
        "",
        f"‡ The forecast goes more than {config.FLOOR_MARGIN_MM} mm below the district's lowest real value in at "
        "least one month.",
        "",
        f"![Real values and Prophet's forecasts for {config.EXAMPLE_DISTRICT}](../figures/{EXAMPLE_CHART})",
        "",
        f"{config.EXAMPLE_DISTRICT} was named as the example before any result was seen, because it is the "
        "provincial capital. It was not picked for how its forecast looks.",
        "",
        "## The floor",
        "",
        f"Each district has a lowest level that it returns to and stays on. {floor['values_on_floor']:,} of "
        f"{len(groundwater):,} real values lie within {config.FLOOR_MARGIN_MM} mm of their district's lowest value. "
        f"In {floor['districts_sharing_it']} districts that lowest value is within {config.FLOOR_MARGIN_MM} mm of "
        f"{floor['typical_lowest_mm']:.2f} mm, the middle district's lowest value. This looks like a lower limit "
        "of NASA's land model: the modelled store is empty and cannot fall further. That reading is an inference "
        "from the values. It has not been confirmed in NASA's documentation.",
        "",
        "A model that carries a falling trend forward can forecast below this level, which the source data would "
        "never show.",
        "",
        "| Model | New forecast: months below the district's lowest value | Districts affected | Backtest: forecast "
        "months below it (%) |",
        "|---|---:|---:|---:|",
        *[f"| {label(model)} | {floor['final_months_below'][model]:,} | {floor['final_districts_below'][model]} | "
          f"{floor['test_percent_below'][model]:.1f} |" for model in MODELS],
        "",
        "The forecasts were not changed to respect the floor: the method was fixed before this was found. Whether "
        "to hold forecasts at the floor is an open decision for the supervisor.",
        "",
        "## Checks",
        "",
        "**GRACE gap months.** The months between the two GRACE missions come from the model alone. Leaving them "
        "out of the comparison changes the middle district's whole-horizon RMSE as follows.",
        "",
        "| | " + " | ".join(label(model) for model in MODELS) + " |",
        "|---|" + "---:|" * len(MODELS),
        f"| All forecast months | {per_model(whole.median(), 2)} |",
        f"| Without the gap months | {per_model(gap_free.median(), 2)} |",
        "",
        "## Limitations",
        "",
        f"- **Five cut-offs, all in May, and their forecasts overlap.** The {len(config.REPORTING_ORIGINS)} "
        "reported forecasts cover many of the same months, so they are not independent tests. The figures show "
        "how the models did over one stretch of history, not how they must do in future.",
        "- **Districts are not independent.** Neighbouring districts rise and fall together (Part 4), so a count "
        f"of {districts} districts overstates how much separate evidence there is.",
        "- **Settings were chosen on shorter histories** (6 to 9 years) than the ones they are then used on (14 "
        "to 23 years). This is the price of keeping the two groups of cut-offs apart.",
        "- **The floor.** See above. A forecast below a district's lowest value has no counterpart in the data.",
        "- **The groundwater model has no pumping in it** (Part 4's trend report). A forecast continues the "
        "model's past behaviour. It cannot know about new tubewells, new policy or an unusually wet or dry year.",
        "- **GRACE months missing during 2011-2017** for battery management are not marked in the data, so their "
        "effect cannot be checked the way the gap between missions was.",
        f"- **Newest month.** {month_text(trained_until)} cannot be proven complete with the v2 files and is "
        "included.",
        "- **Comparison models carry no band.** Only Prophet's band is stored and tested, as the proposal asks.",
        "",
        f"Data source: {config.SOURCE_LINE.removeprefix('Source: ')}.",
        "",
    ])


def save_charts(backtest, accuracy, forecasts, groundwater, figures_dir):
    """Take the results; save the report's three charts into figures_dir."""
    reported = reported_rows(backtest)
    districts = accuracy["district_id"].nunique()
    note = "Each value is an average over a whole district, not a single-well measurement."
    plots.save_chart(plots.horizon_lines(
        middle_district(accuracy, "rmse_mm"), "Forecast error grows with the horizon",
        f"Typical miss (RMSE) in the middle district of {districts}, from {len(config.REPORTING_ORIGINS)} past "
        "cut-offs. Lower is better.", "RMSE (mm of stored water)", note), Path(figures_dir) / ERROR_CHART)
    plots.save_chart(plots.coverage_bars(
        band_coverage(reported), "How often the real value fell inside Prophet's band",
        f"All {districts} districts and {len(config.REPORTING_ORIGINS)} past cut-offs together.", note),
        Path(figures_dir) / COVERAGE_CHART)

    district_id = clean.district_ids()[config.EXAMPLE_DISTRICT]
    prophet = config.MODEL_PROPHET

    def by_month(rows, columns):
        return rows.assign(month=pd.to_datetime(rows["month"])).set_index("month")[columns]

    actual = by_month(groundwater[groundwater["district_id"] == district_id], "gws_mm")
    test = reported[(reported["district_id"] == district_id) & (reported["model"] == prophet)
                    & (reported["origin"] == reported["origin"].max())]
    final = forecasts[(forecasts["district_id"] == district_id) & (forecasts["model"] == prophet)]
    plots.save_chart(plots.forecast_example(
        actual, by_month(test, "predicted_mm"), by_month(final, ["yhat_mm", "lower_mm", "upper_mm"]),
        f"{config.EXAMPLE_DISTRICT}: real groundwater storage and Prophet's forecasts",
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

def input_fingerprint(matrix):
    """Take every district's values; return one fingerprint of everything the results depend on.

    That is the data, the settings, the versions of the two forecasting libraries, and the forecasting code
    itself. If the fingerprint matches the one saved with the results, nothing has changed and the slow
    fitting can be skipped.
    """
    settings = (config.FORECAST_HORIZON_MONTHS, config.PROPHET_INTERVAL_WIDTH, config.FORECAST_MODELS,
                config.TUNING_ORIGINS, config.REPORTING_ORIGINS, config.PROPHET_CHANGEPOINT_PRIOR_SCALES,
                config.ARIMA_CANDIDATES, config.ARIMA_MAX_ITERATIONS, config.FORECAST_RANDOM_SEED)
    parts = [matrix.to_csv(lineterminator="\n"), repr(settings), metadata.version("prophet"),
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
    3. The same chosen settings make the final forecast from the whole record.
    """
    tuning_rows = forecast.map_districts(pool, backtest_district, matrix, config.TUNING_ORIGINS,
                                         forecast.CANDIDATES, label="Choosing settings")
    table = tuning_table(tuning_rows)
    chosen = chosen_settings(table)
    reporting_rows = forecast.map_districts(pool, backtest_district, matrix, config.REPORTING_ORIGINS,
                                            {model: (setting,) for model, setting in chosen.items()},
                                            label="Measuring accuracy")
    forecasts = forecast.forecast_all_districts(pool, matrix, chosen)
    backtest = pd.concat([keep_chosen(tuning_rows, table), reporting_rows]).sort_values(
        ["district_id", "model", "origin", "month"], ignore_index=True)
    return backtest, accuracy_rows(backtest), forecasts, table


def save_results(backtest, accuracy, forecasts, table, fingerprint, backtest_csv, accuracy_csv, forecast_csv,
                 run_file):
    """Take every result; write the three result files and the record of the run."""
    Path(backtest_csv).parent.mkdir(parents=True, exist_ok=True)
    month_text = {"month": backtest["month"].astype(str), "origin": backtest["origin"].astype(str)}
    # A fixed line ending gives byte-identical output on every computer.
    backtest.assign(**month_text)[clean.BACKTEST_COLUMNS].to_csv(backtest_csv, index=False, lineterminator="\n")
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
    groundwater, _ = clean.split_combined(combined_csv)
    matrix = forecast.monthly_values(groundwater)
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

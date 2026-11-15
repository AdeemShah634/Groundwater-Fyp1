"""Stress levels: how low each month's groundwater is against the same district's own record. No database code here.

Run from the project root: python -m core.stress
This writes the stress report and its maps. python -m core.db stores the stress levels in the database.
"""

import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from core import analysis, clean, config, plots

logger = logging.getLogger(__name__)

STRESS_COLUMNS = ["district_id", "month", "value_mm", "percentile", "stress_level", "is_forecast", "on_floor"]
LATEST_MAP = "part-06-stress-map-latest.png"
FORECAST_MAPS = "part-06-stress-maps-forecast.png"
# Each level's percentile range in words, made from the limits in core/config.py
BAND_TEXT = {
    config.STRESS_SEVERE: f"below {config.STRESS_SEVERE_BELOW}",
    config.STRESS_CRITICAL: f"{config.STRESS_SEVERE_BELOW} to below {config.STRESS_CRITICAL_BELOW}",
    config.STRESS_MODERATE: f"{config.STRESS_CRITICAL_BELOW} to {config.STRESS_MODERATE_UP_TO}",
    config.STRESS_STABLE: f"above {config.STRESS_MODERATE_UP_TO}",
}
FLOOR_LABEL = f"On the floor: within {config.FLOOR_MARGIN_MM} mm of the\ndistrict's lowest real value, or under it"


# --- The floor ---

def lowest_values(groundwater):
    """Take the groundwater table; return each district's lowest real value (mm), by district_id."""
    return groundwater.groupby("district_id")["gws_mm"].min()


def on_floor(values, district_ids, lowest):
    """Take values, the district_id of each, and each district's lowest real value; return True where a value is on the floor.

    On the floor means within config.FLOOR_MARGIN_MM of the lowest real value, or under it. Many districts return
    to that level and stay there (found in Part 5), so among such months the percentile is decided by differences
    too small to mean anything. The flag marks them; the stress level itself is never changed.
    """
    return values - district_ids.map(lowest) <= config.FLOOR_MARGIN_MM


# --- Percentiles and stress levels ---

def calendar_month(months):
    """Take a column of dates; return each one's calendar month, 1 to 12."""
    return pd.to_datetime(months).dt.month.rename("calendar_month")


def percentiles_in_own_history(values, district_ids, months, groundwater):
    """Take values with the district_id and month of each, and the real groundwater table; return each value's percentile.

    A value is ranked only among the same district's real values for the same calendar month (Septembers with
    Septembers), over the full record. A real month is part of its own history. A forecast month is compared with
    the real record only, never with other forecasts.
    """
    real = groundwater["gws_mm"].groupby([groundwater["district_id"], calendar_month(groundwater["month"])])
    histories = {key: history.to_numpy() for key, history in real}
    percentiles = pd.Series(np.nan, index=values.index)
    # One call per district and calendar month (35 x 12), each rating all of that group's values at once
    for key, group in values.groupby([district_ids, calendar_month(months)]):
        percentiles.loc[group.index] = stats.percentileofscore(histories[key], group.to_numpy(),
                                                               kind=config.STRESS_PERCENTILE_KIND)
    return percentiles


def stress_levels(percentiles):
    """Take percentiles; return each one's stress level, using the bands in core/config.py."""
    bands = [percentiles < config.STRESS_SEVERE_BELOW, percentiles < config.STRESS_CRITICAL_BELOW,
             percentiles <= config.STRESS_MODERATE_UP_TO]
    levels = np.select(bands, [config.STRESS_SEVERE, config.STRESS_CRITICAL, config.STRESS_MODERATE],
                       default=config.STRESS_STABLE)
    return pd.Series(levels, index=percentiles.index)


def build_stress_rows(groundwater, forecasts):
    """Take the groundwater table and the forecast rows; return one stress row per district and month, sorted.

    The rows are every real month, then every future month of the model shown (config.MODEL_SHOWN), ready for
    the database. An empty groundwater value stops the run: it must never be given a level.
    """
    if groundwater["gws_mm"].isna().any():
        raise clean.DataValidationError("A groundwater value is empty, so no stress level can be worked out for it. "
                                        "How such months are handled is decided in Part 7 (see PROGRESS.md).")
    shown = forecasts[forecasts["model"] == config.MODEL_SHOWN]
    rows = pd.concat([
        pd.DataFrame({"district_id": groundwater["district_id"], "month": groundwater["month"],
                      "value_mm": groundwater["gws_mm"], "is_forecast": False}),
        pd.DataFrame({"district_id": shown["district_id"], "month": shown["month"], "value_mm": shown["yhat_mm"],
                      "is_forecast": True}),
    ], ignore_index=True)
    rows["percentile"] = percentiles_in_own_history(rows["value_mm"], rows["district_id"], rows["month"], groundwater)
    rows["stress_level"] = stress_levels(rows["percentile"])
    rows["on_floor"] = on_floor(rows["value_mm"], rows["district_id"], lowest_values(groundwater))
    return rows.sort_values(["district_id", "month"], ignore_index=True)[STRESS_COLUMNS]


def band_crossing(forecasts, groundwater):
    """Take the forecast rows and the real groundwater table; return each forecast month of the model shown, with
    crosses = True where the two ends of its 80% band fall in different stress levels.

    There the forecast cannot say which level the month will be in.
    """
    shown = forecasts[forecasts["model"] == config.MODEL_SHOWN]
    lower, upper = (stress_levels(percentiles_in_own_history(shown[end], shown["district_id"], shown["month"],
                                                             groundwater)) for end in ("lower_mm", "upper_mm"))
    return shown[["district_id", "month", "horizon_month"]].assign(crosses=(lower != upper).to_numpy())


# --- What the results show ---

def level_shares(rows):
    """Take stress rows; return the share of them in each stress level (%), worst level first."""
    return rows["stress_level"].value_counts(normalize=True).reindex(config.STRESS_LEVELS, fill_value=0) * 100


def month_name(month):
    """Take a date; return its month in words, such as 'May 2026'."""
    return f"{month:%B %Y}"


def names(district_ids):
    """Take district_ids; return their names in words, such as 'Chagai, Kharan and Nushki'."""
    words = sorted(analysis.DISTRICT_BY_ID[district_id] for district_id in district_ids)
    if len(words) <= 1:
        return "".join(words) or "none"
    return ", ".join(words[:-1]) + f" and {words[-1]}"


def share_range(shares):
    """Take one share per district (%); return their range in words, or a single figure if they all agree."""
    low, high = f"{shares.min():.1f}%", f"{shares.max():.1f}%"
    return low if low == high else f"{low} to {high}"


def counts_text(rows):
    """Take stress rows; return how many are in each level, in words, worst level first."""
    counts = rows["stress_level"].value_counts().reindex(config.STRESS_LEVELS, fill_value=0)
    return ", ".join(f"{count} {level}" for level, count in counts.items())


def position_lines(real):
    """Take the real stress rows; return lines saying which places in a district's ranking fall in each level.

    A district has only 23 or 24 values for each calendar month, so the levels are a few fixed places each.
    """
    sizes = real.groupby(["district_id", calendar_month(real["month"])]).size()
    lines = []
    for count in sorted(set(sizes)):
        places = np.arange(count)
        levels = stress_levels(pd.Series(stats.percentileofscore(places, places, kind=config.STRESS_PERCENTILE_KIND)))
        per_level = levels.value_counts().reindex(config.STRESS_LEVELS, fill_value=0)
        lines.append(f"- With {count} values (when no two are equal): Severe is the lowest {per_level.iloc[0]}, "
                     f"Critical the next {per_level.iloc[1]}, Moderate the next {per_level.iloc[2]}, and the other "
                     f"{per_level.iloc[3]} are Stable.")
    return lines


def latest_table(latest):
    """Take the stress rows of the newest real month; return report table rows, lowest percentile first."""
    return [f"| {analysis.DISTRICT_BY_ID[row.district_id]} | {row.value_mm:.1f} | {row.percentile:.1f} | "
            f"{row.stress_level} | {'yes' if row.on_floor else ''} |"
            for row in latest.sort_values(["percentile", "district_id"]).itertuples()]


def forecast_year_table(rated):
    """Take the forecast stress rows with their band check and horizon year; return one report table row per year."""
    lines = []
    for year, rows in rated.groupby("horizon_year"):
        shares = level_shares(rows)
        lines.append(f"| {year} | {month_name(rows['month'].min())} to {month_name(rows['month'].max())} | "
                     + " | ".join(f"{shares[level]:.1f}" for level in config.STRESS_LEVELS)
                     + f" | {rows['percentile'].median():.1f} | {rows['on_floor'].mean() * 100:.1f} | "
                       f"{rows['crosses'].mean() * 100:.1f} |")
    return lines


def floor_table(floor):
    """Take the real stress rows on the floor; return report table rows: how many fell in each level."""
    shares = level_shares(floor)
    counts = floor["stress_level"].value_counts().reindex(config.STRESS_LEVELS, fill_value=0)
    return [f"| {level} | {counts[level]:,} | {shares[level]:.1f} |" for level in config.STRESS_LEVELS]


def build_report(stress_rows, rated, below_floor_rows):
    """Take every stress row, the forecast rows with their band check and horizon year, and the shown model's
    forecasts under the floor; return the stress report as Markdown text."""
    real = stress_rows[~stress_rows["is_forecast"]]
    newest = real["month"].max()
    latest = real[real["month"] == newest]
    latest_floor = latest[latest["on_floor"]]
    floor = real[real["on_floor"]]
    per_district = real.groupby("district_id")["stress_level"].value_counts(normalize=True).unstack(
        fill_value=0).reindex(columns=config.STRESS_LEVELS, fill_value=0) * 100
    by_year = rated.groupby("horizon_year")
    first_year, last_year = by_year.get_group(rated["horizon_year"].min()), by_year.get_group(rated["horizon_year"].max())
    worst_two = list(config.STRESS_LEVELS[:2])
    model = config.MODEL_LABELS[config.MODEL_SHOWN]
    stable_on_floor = latest_floor[latest_floor["stress_level"] == config.STRESS_STABLE]
    below_rated = stress_rows.merge(below_floor_rows[["district_id", "month"]], on=["district_id", "month"])
    return "\n".join([
        "# Part 06 — Stress levels",
        "",
        "Generated by `python -m core.stress`. The tables and numbers come from the data each time it runs. "
        "Groundwater values are stored water in mm, not depth to the water table. Every value is an average over a "
        "whole district at about 28 km resolution, not a single-well measurement.",
        "",
        "## Summary",
        "",
        f"- **{month_name(newest)}, the newest real month:** {counts_text(latest)}.",
        f"- **On the floor in {month_name(newest)}:** {len(latest_floor)} districts ({names(latest_floor['district_id'])}) "
        f"are within {config.FLOOR_MARGIN_MM} mm of their lowest real value. {len(stable_on_floor)} of them are shown "
        f"as Stable ({names(stable_on_floor['district_id'])}). The level is not changed; the `on_floor` flag marks them.",
        f"- **Whole record:** {len(floor):,} of {len(real):,} real months ({len(floor) / len(real) * 100:.1f}%) are "
        f"on the floor, in {floor['district_id'].nunique()} districts. The formula still gives them every level, "
        f"including {level_shares(floor)[config.STRESS_STABLE]:.1f}% Stable.",
        f"- **Forecast ({model}, the model shown):** Severe or Critical in "
        f"{level_shares(first_year)[worst_two].sum():.1f}% of district-months in year 1 and "
        f"{level_shares(last_year)[worst_two].sum():.1f}% in year 5; Stable in "
        f"{level_shares(last_year)[config.STRESS_STABLE]:.1f}% in year 5. {model}'s forecast stays close to each "
        "district's usual level for the month (the middle forecast month sits at percentile "
        f"{last_year['percentile'].median():.1f} in year 5), and it cannot foresee a drought: rainfall is not an input.",
        f"- **Forecast uncertainty:** the 80% band reaches into another level in "
        f"{first_year['crosses'].mean() * 100:.1f}% of forecast months in year 1 and "
        f"{last_year['crosses'].mean() * 100:.1f}% in year 5. A forecast level should be read as \"about usual, "
        "with wide uncertainty\", not as a prediction that a district will be Stable.",
        f"- **Forecasts under the floor:** {len(below_rated)} forecast months are under their district's lowest real "
        f"value (flagged `below_floor` in Part 5). Each is Severe, with percentile "
        f"{below_rated['percentile'].max():.0f}: it lies under every real value.",
        "",
        "## How a stress level is worked out",
        "",
        "Each month's groundwater storage is ranked among the same district's real values for the same calendar month "
        "over the full record (Mays with Mays), with "
        f'`scipy.stats.percentileofscore(history, value, kind="{config.STRESS_PERCENTILE_KIND}")`. The percentile is '
        "the share of those values below it, counting a tie as half. The bands are aligned with the US Drought "
        "Monitor classes, which NASA's GRACE-based drought indicators use.",
        "",
        "| Stress level | Percentile | Colour |",
        "|---|---|---|",
        *[f"| {level} | {BAND_TEXT[level]} | `{config.STRESS_COLOURS[level]}` |" for level in config.STRESS_LEVELS],
        "",
        f"Forecast months use the forecast of {model}, the model shown, and are compared with the real record only, "
        "never with other forecasts.",
        "",
        "**What a level does and does not say.** A percentile compares a district only with itself. Over the real "
        "record every district therefore spends the same share of months in each level, give or take ties: "
        + ", ".join(f"{level} {share_range(per_district[level])}" for level in config.STRESS_LEVELS)
        + ". A level says when a district is low for itself. It does not say which district holds less water, and "
        "it cannot rank districts: that is the job of the risk index.",
        "",
        "Each district has only 23 or 24 values for a calendar month, so each level is a few fixed places in the "
        "ranking:",
        "",
        *position_lines(real),
        "",
        f"## {month_name(newest)}, the newest real month",
        "",
        "| District | Groundwater (mm) | Percentile | Stress level | On the floor |",
        "|---|---:|---:|---|---|",
        *latest_table(latest),
        "",
        f"![Stress level map, {month_name(newest)}](../figures/{LATEST_MAP})",
        "",
        "## Forecast stress levels per horizon year",
        "",
        f"Share of the {len(first_year)} district-months in each year (%), and the middle (median) percentile of the "
        f"forecast months. The last column is how often the two ends of {model}'s 80% band fall in different levels: "
        "there the forecast cannot say which level the month will be in.",
        "",
        "| Year | Months | Severe | Critical | Moderate | Stable | Middle percentile | On the floor | "
        "Band reaches another level |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
        *forecast_year_table(rated),
        "",
        "Part 5 found that forecast error roughly triples after year 1. A forecast stress level is only as certain as "
        "the forecast, so it becomes less certain with every year ahead.",
        "",
        f"![Stress level maps, {model} forecast](../figures/{FORECAST_MAPS})",
        "",
        "## The floor",
        "",
        "Many districts return to the same lowest level and stay there (found in Part 5). Among months on that floor "
        f"the values differ by less than {config.FLOOR_MARGIN_MM} mm, far less than the forecast's year-1 error of about "
        "5 mm, yet the percentile still ranks them. The same storage can therefore be called Severe in one year and "
        "Stable in another. Syed decided on 16 November 2026 that the levels are not changed: months within "
        f"{config.FLOOR_MARGIN_MM} mm of the district's lowest real value, or under it, are flagged `on_floor` so the "
        "map and the reports can mark them.",
        "",
        f"Levels of the {len(floor):,} real months on the floor:",
        "",
        "| Stress level | Months | Share (%) |",
        "|---|---:|---:|",
        *floor_table(floor),
        "",
        "NASA's documentation states no lower limit for groundwater storage (checked on 15 November 2026), so what the "
        "floor is remains an inference.",
        "",
        "## Colours",
        "",
        "The four colours are fixed by CLAUDE.md. A colour-blindness check (16 November 2026, with the chart "
        "validator used in Part 5) found Severe's brown and Critical's red hard to tell apart for red-blind readers, "
        "and close even with full colour vision; Critical against Stable is borderline, and yellow is faint on white. "
        "The colours were not changed. On the maps, Critical districts also carry diagonal lines and Severe districts "
        "crossed lines, a triangle marks each district on the floor, and the tables above give every level in words.",
        "",
        "## Limitations",
        "",
        "- **Relative to each district's own record.** A Stable district may hold less water than a Severe one.",
        "- **The record grows.** Every percentile is worked out again when a new month arrives, so the level of a past "
        "month can change.",
        "- **The floor.** See above. The groundwater model has no pumping in it (Part 4), so the floor may say more "
        "about the model than about the aquifer.",
        f"- **Forecast months.** {model} was chosen as the model shown after the reporting results were seen (Part 5). "
        "Forecast levels grow less certain each year.",
        "- **Districts are smaller than GRACE can separate** (Part 4), so differences between districts rest heavily "
        "on the model.",
        "- **GRACE gap months** (July 2017 to May 2018) are included, as in Parts 4 and 5.",
        "",
        f"Data source: {config.SOURCE_LINE.removeprefix('Source: ')}.",
        "",
    ])


def save_maps(stress_rows, shapes, figures_dir):
    """Take every stress row and the district shapes; save the newest month's map and the forecast maps."""
    model = config.MODEL_LABELS[config.MODEL_SHOWN]
    labels = {level: f"{level}: percentile {BAND_TEXT[level]}" for level in config.STRESS_LEVELS}
    newest = stress_rows.loc[~stress_rows["is_forecast"], "month"].max()

    def panel(month):
        rows = stress_rows[stress_rows["month"] == month]
        return dict(zip(rows["district_id"], rows["stress_level"])), list(rows.loc[rows["on_floor"], "district_id"])

    levels, floor = panel(newest)
    named = plots.label_positions(shapes, {district_id: analysis.DISTRICT_BY_ID[district_id]
                                           for district_id, level in levels.items()
                                           if level != config.STRESS_STABLE or district_id in floor})
    plots.save_chart(plots.stress_map(
        shapes, levels, floor, named, f"Groundwater stress level, {month_name(newest)}",
        f"Each district against its own {newest:%B} values, {stress_rows['month'].min():%Y} to {newest:%Y}. "
        "Named if not Stable or on the floor.", config.DISTRICT_AVERAGE_NOTE, labels, FLOOR_LABEL),
        Path(figures_dir) / LATEST_MAP)

    panels = [(f"{month_name(newest)}: real", *panel(newest))]
    for year in range(1, config.FORECAST_HORIZON_MONTHS // config.MONTHS_PER_YEAR + 1):
        month = (pd.Timestamp(newest) + pd.DateOffset(years=year)).date()
        panels.append((f"{month_name(month)}: {model} forecast, year {year}", *panel(month)))
    plots.save_chart(plots.stress_map_grid(
        shapes, panels, f"Groundwater stress level each {newest:%B}: real, then {model}'s forecast",
        f"{config.DISTRICT_AVERAGE_NOTE} Forecast levels grow less certain each year.", labels, FLOOR_LABEL),
        Path(figures_dir) / FORECAST_MAPS)


# --- Run everything ---

def run_stress(combined_csv=config.COMBINED_CSV, forecast_csv=config.FORECAST_CSV, run_file=config.FORECAST_RUN_FILE,
               districts_geojson=config.DISTRICTS_GEOJSON, report_path=config.STRESS_REPORT,
               figures_dir=config.FIGURES_DIR):
    """Work out the stress levels from the project's files, then write the stress report and maps. Returns the report."""
    # Part 5's rule for horizon years lives with the backtest, which loads Prophet. Only the report needs it, so it
    # is loaded here rather than at the top, where it would slow down every database rebuild.
    from core import evaluate

    groundwater, _ = clean.split_combined(combined_csv)
    forecasts = clean.build_forecast_rows(forecast_csv, run_file)
    stress_rows = build_stress_rows(groundwater, forecasts)
    crossing = band_crossing(forecasts, groundwater)
    rated = stress_rows[stress_rows["is_forecast"]].merge(crossing, on=["district_id", "month"])
    rated["horizon_year"] = evaluate.horizon_year(rated["horizon_month"])
    below = forecasts[(forecasts["model"] == config.MODEL_SHOWN) & forecasts["below_floor"]]

    save_maps(stress_rows, plots.district_shapes(clean.build_district_rows(districts_geojson)), figures_dir)
    report = build_report(stress_rows, rated, below)
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    # A fixed line ending gives byte-identical output on every computer.
    Path(report_path).write_text(report, encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    run_stress()
    logger.info("Wrote the report to %s", config.STRESS_REPORT)
    logger.info("Wrote the maps to %s", config.FIGURES_DIR)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

# Prepares the figures of the Dataset Explorer page and the two CSV downloads.

import numpy as np
import pandas as pd

from core import analysis, config

MONTHLY_COLUMNS = ["district_id", "district", "month", "gws_mm", "rain_mm", "grace_gap", "gws_flag", "rain_flag"]
DEMAND_COLUMNS = ["district_id", "district", "population_2023", "tubewells_total", "pop_density_per_km2",
                  "tubewells_per_100_km2", "tubewells_estimated", "shares_pbs_figures_with", "pct_individually_owned"]


# The trend line goes through the middle value at the middle month, with Sen's slope.
def trend_line(values, slope_per_year):
    present = np.flatnonzero(~np.isnan(values))
    start = np.nanmedian(values) - np.median(present) / config.MONTHS_PER_YEAR * slope_per_year
    return start, start + slope_per_year * (len(values) - 1) / config.MONTHS_PER_YEAR


def demand_notes(row):
    notes = []
    if row["name"] in config.DISTRICT_DATA_NOTES:
        notes.append(config.DISTRICT_DATA_NOTES[row["name"]])
    if isinstance(row["shares_pbs_figures_with"], str):
        sharing = row["shares_pbs_figures_with"].split("+")
        notes.append(config.DEMAND_NOTES["shared"].format(districts=" and ".join(sharing)))
    if row["tubewells_estimated"]:
        notes.append(config.DEMAND_NOTES["estimated"])
    return notes


def past_years(values, year_end_month):
    means = values.rolling(config.MONTHS_PER_YEAR).mean()
    return means[(means.index.month == year_end_month) & means.notna().to_numpy()].to_numpy()


def latest_and_long_term(values):
    return values.iloc[-config.MONTHS_PER_YEAR:].mean(), past_years(values, values.index[-1].month).mean()


def district_rows(groundwater, rainfall, trends, demand, districts):
    matrix = analysis.monthly_matrix(groundwater, "gws_mm")
    lowest = analysis.lowest_values(groundwater)
    missing_groundwater = groundwater["gws_mm"].isna().groupby(groundwater["district_id"]).sum()
    missing_rainfall = rainfall["rain_mm"].isna().groupby(rainfall["district_id"]).sum()
    slopes = trends[trends["variable"] == config.VARIABLE_GROUNDWATER].set_index("district_id")["sen_slope_mm_per_year"]
    demand_by_id = demand.set_index("district_id")
    rows = []
    for district in districts:
        district_id = district["district_id"]
        values = matrix.loc[district_id]
        latest_year, long_term = latest_and_long_term(values)
        line_start, line_end = trend_line(values.to_numpy(dtype=float), slopes[district_id])
        figures = demand_by_id.loc[district_id].to_dict()
        rows.append({
            "district_id": district_id,
            "name": district["name"],
            "latest_mm": float(values.iloc[-1]),
            "difference_mm": float(latest_year - long_term),
            "below_long_term": bool(latest_year < long_term),
            "trend": {"sen_slope_mm_per_year": float(slopes[district_id]), "line_start_mm": float(line_start),
                      "line_end_mm": float(line_end)},
            "floor_mm": float(lowest[district_id]),
            "quality": {"months": int(values.size),
                        "missing_groundwater": int(missing_groundwater[district_id]),
                        "missing_rainfall": int(missing_rainfall[district_id])},
            "demand": {"population_2023": int(figures["population_2023"]),
                       "tubewells_total": int(figures["tubewells_total"]),
                       "tubewells_estimated": bool(figures["tubewells_estimated"])},
            "notes": demand_notes(figures | {"name": district["name"]}),
        })
    return {"latest_month": str(matrix.columns[-1]),
            "below_long_term": sum(row["below_long_term"] for row in rows),
            "districts": rows}


def monthly_csv(groundwater, rainfall, districts):
    names = pd.DataFrame(districts)[["district_id", "name"]].rename(columns={"name": "district"})
    table = (groundwater.rename(columns={"quality_flag": "gws_flag"})
             .merge(rainfall.rename(columns={"quality_flag": "rain_flag"}), on=["district_id", "month"])
             .merge(names, on="district_id")
             .sort_values(["district_id", "month"]))
    table["month"] = pd.to_datetime(table["month"]).dt.strftime("%Y-%m")
    return table[MONTHLY_COLUMNS].to_csv(index=False, lineterminator="\n")


def demand_csv(demand, districts):
    names = pd.DataFrame(districts)[["district_id", "name"]].rename(columns={"name": "district"})
    table = demand.merge(names, on="district_id").sort_values("district_id")
    return table[DEMAND_COLUMNS].to_csv(index=False, lineterminator="\n")

import numpy as np
import pandas as pd

from core import analysis, config, stress

MONTHLY_COLUMNS = ["district_id", "district", "month", "gws_mm", "rain_mm", "grace_gap", "gws_flag", "rain_flag"]
DEMAND_COLUMNS = ["district_id", "district", "population_2023", "tubewells_total", "pop_density_per_km2",
                  "tubewells_per_100_km2", "tubewells_estimated", "shares_pbs_figures_with", "pct_individually_owned"]


def number_or_none(value):
    return None if pd.isna(value) else float(value)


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
    if pd.isna(row["pct_individually_owned"]):
        notes.append(config.DEMAND_NOTES["no_ownership"])
    return notes


def past_years(values, year_end_month):
    means = values.rolling(config.MONTHS_PER_YEAR).mean()
    return means[(means.index.month == year_end_month) & means.notna().to_numpy()].to_numpy()


def latest_and_long_term(values):
    return values.iloc[-config.MONTHS_PER_YEAR:].mean(), past_years(values, values.index[-1].month).mean()


def district_rows(groundwater, rainfall, trends, demand, districts):
    matrix = analysis.monthly_matrix(groundwater, "gws_mm")
    newest = matrix.columns[-1]
    lowest = stress.lowest_values(groundwater)
    by_district = groundwater["district_id"]
    floor_months = stress.on_floor(groundwater["gws_mm"], by_district, lowest).groupby(by_district).sum()
    missing_groundwater = groundwater["gws_mm"].isna().groupby(by_district).sum()
    missing_rainfall = rainfall["rain_mm"].isna().groupby(rainfall["district_id"]).sum()
    grace_gap_months = (groundwater["grace_gap"] == 1).groupby(by_district).sum()
    flagged = ((groundwater.set_index(["district_id", "month"])["quality_flag"] != config.FLAG_OK)
               | (rainfall.set_index(["district_id", "month"])["quality_flag"] != config.FLAG_OK))
    flagged_months = flagged.groupby(level="district_id").sum()
    slopes = trends[trends["variable"] == config.VARIABLE_GROUNDWATER].set_index("district_id")
    demand_by_id = demand.set_index("district_id")
    rows = []
    for district in districts:
        district_id = district["district_id"]
        values = matrix.loc[district_id]
        latest_year, long_term = latest_and_long_term(values)
        trend = slopes.loc[district_id]
        line_start, line_end = trend_line(values.to_numpy(dtype=float), trend["sen_slope_mm_per_year"])
        figures = demand_by_id.loc[district_id].to_dict()
        rows.append({
            "district_id": district_id,
            "name": district["name"],
            "boundary_mismatch": bool(district["boundary_mismatch"]),
            "latest_mm": float(values.iloc[-1]),
            "last_12_months_mm": float(latest_year),
            "long_term_mm": float(long_term),
            "difference_mm": float(latest_year - long_term),
            "below_long_term": bool(latest_year < long_term),
            "trend": {"sen_slope_mm_per_year": float(trend["sen_slope_mm_per_year"]),
                      "mk_p_value": float(trend["mk_p_value"]), "trend": trend["trend"],
                      "significant": bool(trend["mk_p_value"] < config.SIGNIFICANCE_LEVEL),
                      "corrected_p_value": float(trend["corrected_p_value"]),
                      "corrected_trend": analysis.corrected_trend(trend["sen_slope_mm_per_year"],
                                                                  trend["corrected_p_value"]),
                      "line_start_mm": float(line_start), "line_end_mm": float(line_end)},
            "floor_mm": float(lowest[district_id]),
            "floor_months": int(floor_months[district_id]),
            "quality": {"months": int(values.size),
                        "missing_groundwater": int(missing_groundwater[district_id]),
                        "missing_rainfall": int(missing_rainfall[district_id]),
                        "flagged_months": int(flagged_months[district_id]),
                        "grace_gap_months": int(grace_gap_months[district_id])},
            "demand": {"population_2023": int(figures["population_2023"]),
                       "tubewells_total": int(figures["tubewells_total"]),
                       "pop_density_per_km2": float(figures["pop_density_per_km2"]),
                       "tubewells_per_100_km2": float(figures["tubewells_per_100_km2"]),
                       "pct_individually_owned": number_or_none(figures["pct_individually_owned"]),
                       "tubewells_estimated": bool(figures["tubewells_estimated"]),
                       "shares_pbs_figures_with": figures["shares_pbs_figures_with"]
                       if isinstance(figures["shares_pbs_figures_with"], str) else None},
            "notes": demand_notes(figures | {"name": district["name"]}),
        })
    years = len(past_years(matrix.iloc[0], newest.month))
    return {"latest_month": str(newest),
            "latest_period": [str(newest - config.MONTHS_PER_YEAR + 1), str(newest)],
            "long_term_period": [str(newest - years * config.MONTHS_PER_YEAR + 1), str(newest)],
            "long_term_years": years,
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

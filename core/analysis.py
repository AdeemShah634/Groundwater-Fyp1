# Measures the groundwater and rainfall trends with Sen's slope and the Mann-Kendall tests.

import pandas as pd
import pymannkendall

from core import config

TREND_COLUMNS = ["district_id", "variable", "sen_slope_mm_per_year", "mk_p_value", "trend", "corrected_p_value"]


def monthly_matrix(monthly, value_column):
    months = pd.to_datetime(monthly["month"]).dt.to_period("M")
    matrix = monthly.assign(month=months).pivot(index="district_id", columns="month", values=value_column)
    return matrix.reindex(columns=pd.period_range(months.min(), months.max(), freq="M"))


def twelve_month_totals(rainfall):
    matrix = monthly_matrix(rainfall, "rain_mm")
    months_per_year = config.MONTHS_PER_YEAR
    whole_years = matrix.iloc[:, len(matrix.columns) % months_per_year:]
    window_ends = [whole_years.columns[position - position % months_per_year + months_per_year - 1]
                   for position in range(len(whole_years.columns))]
    return whole_years.T.groupby(window_ends).sum(min_count=months_per_year).T


# Sen's slope: take the change per year between every two years, then the middle one of all these changes.
# The test compares each month with the same month of other years, so the seasons do not look like a trend.
def seasonal_test(values):
    return pymannkendall.seasonal_test(values, period=config.MONTHS_PER_YEAR, alpha=config.SIGNIFICANCE_LEVEL)


def annual_test(values):
    return pymannkendall.original_test(values, alpha=config.SIGNIFICANCE_LEVEL)


# Groundwater changes slowly, so nearby months are alike and a trend can look clearer than it is.
# This test allows for that. A fall is called clear only if this test finds it too.
def corrected_test(values):
    return pymannkendall.correlated_seasonal_test(values, period=config.MONTHS_PER_YEAR)


def trend_rows(matrix, variable, test):
    results = [test(values) for values in matrix.to_numpy()]
    return pd.DataFrame({
        "district_id": matrix.index,
        "variable": variable,
        "sen_slope_mm_per_year": [result.slope for result in results],
        "mk_p_value": [result.p for result in results],
        "trend": [result.trend for result in results],
    })


def groundwater_trend_rows(groundwater):
    matrix = monthly_matrix(groundwater, "gws_mm")
    rows = trend_rows(matrix, config.VARIABLE_GROUNDWATER, seasonal_test)
    return rows.assign(corrected_p_value=[corrected_test(values).p for values in matrix.to_numpy()])


def build_trend_rows(groundwater, rainfall):
    rows = pd.concat([
        groundwater_trend_rows(groundwater),
        trend_rows(twelve_month_totals(rainfall), config.VARIABLE_RAINFALL_ANNUAL, annual_test),
    ])
    return rows.sort_values(["district_id", "variable"], ignore_index=True)[TREND_COLUMNS]


def lowest_values(groundwater):
    return groundwater.groupby("district_id")["gws_mm"].min()

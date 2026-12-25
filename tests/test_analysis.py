# Tests Sen's slope and the trend tests against a calculation by hand.

import csv
import itertools
import math
import statistics
from collections import defaultdict

import pandas as pd
import pytest

from core import analysis, clean, config

MONTHS = len(clean.expected_months())
SEASONS = [5, 9, 2, 7, 1, 8, 3, 6, 4, 0, 10, 11]


def monthly_table(values):
    months = pd.period_range("2003-02", periods=len(values), freq="M")
    return pd.DataFrame({"district_id": 1, "month": months.to_timestamp().date, "gws_mm": values})


def real_values(column):
    values = defaultdict(list)
    with open(config.COMBINED_CSV, encoding="utf-8", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            values[int(row["district_id"])].append(float(row[column]))
    return values


def yearly_totals(rain):
    whole_years = rain[len(rain) % 12:]
    return [sum(whole_years[start:start + 12]) for start in range(0, len(whole_years), 12)]


# Sen's slope and the p-value. Each group holds one value a year; only values of the same group are compared.
def trend_by_hand(groups):
    slopes, score, variance = [], 0, 0
    for values in groups:
        years = len(values)
        variance += years * (years - 1) * (2 * years + 5) / 18
        for (first, before), (second, after) in itertools.combinations(enumerate(values), 2):
            slopes.append((after - before) / (second - first))
            score += (after > before) - (after < before)
    z = 0 if score == 0 else (score - math.copysign(1, score)) / math.sqrt(variance)
    return statistics.median(slopes), 2 * (1 - statistics.NormalDist().cdf(abs(z)))


@pytest.fixture(scope="module")
def trends():
    rows = analysis.build_trend_rows(*clean.split_combined())
    return {variable: table.set_index("district_id") for variable, table in rows.groupby("variable")}


def test_months_are_put_in_order():
    shuffled = monthly_table([1, 2, 3, 4]).iloc[[3, 0, 2]]
    assert analysis.monthly_matrix(shuffled, "gws_mm").iloc[0].fillna(-1).tolist() == [1, -1, 3, 4]


@pytest.mark.parametrize("mm_per_year, trend", [(3.0, "increasing"), (-2.0, "decreasing"), (0.0, "no trend")])
def test_sen_slope_values(mm_per_year, trend):
    result = analysis.seasonal_test([SEASONS[month % 12] + mm_per_year * month / 12 for month in range(MONTHS)])
    assert result.slope == pytest.approx(mm_per_year)
    assert result.trend == trend


def test_groundwater_trends_by_hand(trends):
    for district_id, values in real_values("gws_mm").items():
        slope, p_value = trend_by_hand([values[month::12] for month in range(12)])
        row = trends["groundwater"].loc[district_id]
        assert row["sen_slope_mm_per_year"] == pytest.approx(slope)
        assert row["mk_p_value"] == pytest.approx(p_value, abs=1e-9)


def test_yearly_rainfall_totals_by_hand():
    totals = analysis.twelve_month_totals(clean.split_combined()[1])
    assert str(totals.columns[-1]) == config.LAST_MONTH
    for district_id, rain in real_values("rain_mm").items():
        assert totals.loc[district_id].tolist() == pytest.approx(yearly_totals(rain))


def test_rainfall_trends_by_hand(trends):
    for district_id, rain in real_values("rain_mm").items():
        slope, p_value = trend_by_hand([yearly_totals(rain)])
        row = trends["rainfall_annual"].loc[district_id]
        assert row["sen_slope_mm_per_year"] == pytest.approx(slope)
        assert row["mk_p_value"] == pytest.approx(p_value, abs=1e-9)


# If all 12 months of a year are the same, they must count as one piece of evidence, not as twelve.
def test_corrected_trend_by_hand():
    yearly = [3, 1, 4, 2, 6, 5, 8, 7, 9, 12, 10, 11, 14, 13, 15, 18, 16, 17, 20, 19, 21, 23, 22]
    years = len(yearly)
    score = sum((after > before) - (after < before) for before, after in itertools.combinations(yearly, 2))
    z = score / math.sqrt(years * (years - 1) * (2 * years + 5) / 18)
    by_hand = 2 * (1 - statistics.NormalDist().cdf(abs(z)))
    row = analysis.groundwater_trend_rows(monthly_table([value for value in yearly for _ in range(12)])).iloc[0]
    assert row["corrected_p_value"] == pytest.approx(by_hand, abs=1e-9)
    assert row["mk_p_value"] < row["corrected_p_value"]


@pytest.mark.skipif(config.LAST_MONTH != "2026-09", reason="these numbers are for the data up to September 2026")
def test_number_of_clear_trends(trends):
    groundwater, rainfall = trends["groundwater"], trends["rainfall_annual"]
    clear = groundwater[groundwater["corrected_p_value"] < 0.05]
    assert len(clear) == 10 and (clear["sen_slope_mm_per_year"] < 0).all()
    assert rainfall["trend"].value_counts().to_dict() == {"no trend": 34, "increasing": 1}

# Tests the figures of the Dataset Explorer page.

import pandas as pd
import pytest

from core import analysis, config, dataset


@pytest.fixture(scope="module")
def matrix():
    return analysis.monthly_matrix(pd.read_csv(config.COMBINED_CSV), "gws_mm")


def test_trend_line_matches_library(matrix):
    for values in matrix.to_numpy():
        result = analysis.seasonal_test(values)
        start, end = dataset.trend_line(values, result.slope)
        assert start == pytest.approx(result.intercept)
        assert end == pytest.approx(result.intercept + result.slope * (len(values) - 1) / 12)


def test_newest_year_against_average():
    months = pd.period_range("2000-10", periods=36, freq="M")
    newest, average = dataset.latest_and_long_term(pd.Series(range(1, 37), index=months))
    assert (newest, average) == (30.5, 18.5)


def test_long_term_average_by_hand(matrix):
    for _, values in matrix.iterrows():
        years = [values.iloc[end - 12:end].mean() for end in range(len(values), 11, -12)]
        assert dataset.latest_and_long_term(values) == pytest.approx((years[0], sum(years) / len(years)))


def test_notes_of_special_districts():
    demand = pd.read_csv(config.DEMAND_CSV).rename(columns={"district": "name"})
    notes = {row["name"]: dataset.demand_notes(row) for row in demand.to_dict("records")}
    assert [name for name, found in notes.items() if found] == [
        "Lasbela", "Lehri", "Shaheed Sikandarabad", "Sibi", "Sohbatpur"]
    assert notes["Sohbatpur"] == [config.DEMAND_NOTES["estimated"]]
    assert notes["Sibi"] == notes["Lehri"]

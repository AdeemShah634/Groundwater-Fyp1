"""Tests for core/dataset.py (step F2): what the Dataset Explorer and the Overview show for each district. The trend line
must be the line pymannkendall itself gives, and "below the long-term average" is checked against the same thing worked
out in another way, on the real data.
"""

import numpy as np
import pandas as pd
import pytest

from core import analysis, config, dataset


@pytest.fixture(scope="module")
def matrix():
    """Return every district's real groundwater values, one row per district (the processed file the database holds)."""
    return analysis.monthly_matrix(pd.read_csv(config.COMBINED_CSV), "gws_mm")


def test_the_trend_line_is_the_line_of_the_seasonal_mann_kendall_test(matrix):
    for district_id, values in matrix.iterrows():
        result = analysis.seasonal_test(values.to_numpy())
        start, end = dataset.trend_line(values.to_numpy(dtype=float), result.slope)
        assert start == pytest.approx(result.intercept), district_id
        assert end == pytest.approx(result.intercept + result.slope * (len(values) - 1) / config.MONTHS_PER_YEAR)


def test_the_trend_line_still_matches_the_library_when_months_are_missing():
    values = np.sin(np.arange(60.0)) + np.arange(60.0) / config.MONTHS_PER_YEAR  # Five years, rising 1 mm a year
    values[[3, 17, 40]] = np.nan
    result = analysis.seasonal_test(values)
    assert dataset.trend_line(values, result.slope)[0] == pytest.approx(result.intercept)


def test_the_newest_year_is_compared_with_every_year_that_ends_in_the_same_month():
    months = pd.period_range("2000-10", periods=36, freq="M")  # Three whole years, October to September
    latest, long_term = dataset.latest_and_long_term(pd.Series(np.arange(1.0, 37.0), index=months))
    assert latest == pytest.approx(30.5)  # The newest 12 values, 25 to 36
    assert long_term == pytest.approx((6.5 + 18.5 + 30.5) / 3)  # The three October-to-September years


def test_below_the_long_term_average_agrees_with_a_calculation_done_another_way(matrix):
    """Here each month is labelled with its 12-month period, and only whole periods are averaged."""
    newest = matrix.columns[-1]
    periods = (matrix.columns + (config.MONTHS_PER_YEAR - newest.month)).year
    for district_id, values in matrix.iterrows():
        yearly = values.groupby(periods).agg(["mean", "size"])
        whole = yearly.loc[yearly["size"] == config.MONTHS_PER_YEAR, "mean"]
        latest, long_term = dataset.latest_and_long_term(values)
        assert latest == pytest.approx(whole.iloc[-1]), district_id
        assert long_term == pytest.approx(whole.mean()), district_id


def test_demand_notes_explain_shared_estimated_and_missing_figures():
    plain = {"name": "Kalat", "shares_pbs_figures_with": None, "tubewells_estimated": 0, "pct_individually_owned": 90.0}
    assert dataset.demand_notes(plain) == []
    assert dataset.demand_notes(plain | {"name": "Sibi", "shares_pbs_figures_with": "Lehri+Sibi"}) == [
        config.DEMAND_NOTES["shared"].format(districts="Lehri and Sibi")]
    assert dataset.demand_notes(plain | {"tubewells_estimated": 1, "pct_individually_owned": float("nan")}) == [
        config.DEMAND_NOTES["estimated"], config.DEMAND_NOTES["no_ownership"]]
    assert dataset.demand_notes(plain | {"name": "Lasbela"}) == [config.DISTRICT_DATA_NOTES["Lasbela"]]

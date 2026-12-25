# Tests that the census figures reach the right districts.

import sys

import pandas as pd
import pytest

from core import clean, config
from scripts import prepare_demand_data


@pytest.fixture(scope="module")
def demand():
    return pd.read_csv(config.DEMAND_CSV).set_index("district")


def test_saved_demand_equals_new_run(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["prepare_demand_data", "--outdir", str(tmp_path)])
    prepare_demand_data.main()
    assert (tmp_path / "demand_by_district.csv").read_bytes() == config.DEMAND_CSV.read_bytes()


def test_every_census_figure_is_used(demand):
    used = demand.drop_duplicates("pbs_district").set_index("pbs_district")
    for path, column in ((config.POPULATION_CSV, "population_2023"), (config.TUBEWELLS_CSV, "tubewells_total"),
                         (config.OWNERSHIP_CSV, "pct_individually_owned")):
        census = pd.read_csv(path).set_index("district")[column].dropna()
        assert used.loc[census.index, column].tolist() == census.tolist()
    assert used["population_2023"].sum() == 14_894_402
    assert used["tubewells_total"].sum() == 147_476 + 45


def test_sibi_and_lehri_share_figures(demand):
    assert demand.index[demand["shares_pbs_figures_with"].notna()].tolist() == ["Lehri", "Sibi"]
    both_areas = demand.loc["Lehri", "area_km2_map"] + demand.loc["Sibi", "area_km2_map"]
    for name in ("Lehri", "Sibi"):
        row = demand.loc[name]
        assert (row["population_2023"], row["tubewells_total"]) == (224_148, 2_400)
        assert row["pop_density_per_km2"] == pytest.approx(224_148 / both_areas, abs=0.01)
        assert row["tubewells_per_100_km2"] == pytest.approx(2_400 / both_areas * 100, abs=0.01)


def test_sohbatpur_tubewells_are_estimated(demand):
    sohbatpur, jaffarabad = demand.loc["Sohbatpur"], demand.loc["Jaffarabad"]
    by_hand = jaffarabad["tubewells_total"] / jaffarabad["area_km2_map"] * sohbatpur["area_km2_map"]
    assert sohbatpur["tubewells_total"] == round(by_hand) == 45
    assert demand.index[demand["tubewells_estimated"] == 1].tolist() == ["Sohbatpur"]
    assert pd.isna(sohbatpur["pct_individually_owned"])


@pytest.mark.parametrize("column, value, problem", [
    ("population_2023", None, "empty population"),
    ("population_2023", 1, "population total"),
    ("tubewells_total", 99_999, "tubewell total"),
    ("tubewells_estimated", 1, "estimated tubewells"),
])
def test_wrong_demand_figure_is_refused(demand, tmp_path, column, value, problem):
    damaged = demand.copy()
    damaged.loc["Awaran", column] = value
    damaged.to_csv(tmp_path / "demand.csv")
    with pytest.raises(clean.DataValidationError, match=problem):
        clean.build_demand_rows(tmp_path / "demand.csv")

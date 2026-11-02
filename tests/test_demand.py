"""Tests for scripts/prepare_demand_data.py and clean.build_demand_rows. No database is needed here.

The expected numbers come from the raw PBS files or are worked out by hand, not from the script being tested.
"""

import sys

import pandas as pd
import pytest

from core import clean, config
from scripts import prepare_demand_data

SIBI_BLOCK_AREA_KM2 = 3290.10 + 4972.42  # Lehri + Sibi map areas
# Table 8.11 and Table 8.12 each add up to this; the PBS printed total is 147,477 because of rounding
PBS_TUBEWELLS_SUM = 147_476
SOHBATPUR_ESTIMATE = 45  # Jaffarabad 98 tubewells / 1,703.72 km2 x Sohbatpur 788.21 km2 = 45.3
BOUNDARY_MISMATCH_DISTRICTS = ("Kalat", "Kharan", "Killa Abdullah", "Killa Saifullah", "Mastung",
                               "Shaheed Sikandarabad", "Sherani", "Zhob")


def run_script(outdir, **arguments):
    """Run the script's main() with the given command-line arguments, writing into outdir."""
    argv = ["prepare_demand_data", "--outdir", str(outdir)]
    for name, value in arguments.items():
        argv += [f"--{name}", str(value)]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sys, "argv", argv)
        prepare_demand_data.main()


@pytest.fixture(scope="module")
def output_folder(tmp_path_factory):
    """Run the script once on the real files, into a temporary folder; return that folder."""
    folder = tmp_path_factory.mktemp("demand")
    run_script(folder)
    return folder


@pytest.fixture(scope="module")
def demand(output_folder):
    """Return the script's output table, indexed by district name."""
    return pd.read_csv(output_folder / "demand_by_district.csv").set_index("district")


# --- What the script produces ---

def test_saved_file_is_what_the_script_produces_now(output_folder):
    fresh = pd.read_csv(output_folder / "demand_by_district.csv")
    assert fresh.equals(pd.read_csv(config.DEMAND_CSV))


def test_one_row_per_map_district(demand):
    assert sorted(demand.index) == list(config.DISTRICT_NAMES)


def test_population_counted_once_per_pbs_district_gives_the_pbs_total(demand):
    assert demand.drop_duplicates("pbs_district")["population_2023"].sum() == config.PBS_POPULATION_TOTAL


def test_ownership_table_adds_no_tubewells(demand):
    """Table 8.12 holds the same tubewells as Table 8.11; only Sohbatpur's estimate may add to the PBS sum."""
    tubewells = demand.drop_duplicates("pbs_district")["tubewells_total"].sum()
    assert tubewells == PBS_TUBEWELLS_SUM + SOHBATPUR_ESTIMATE


def test_surab_figures_reach_shaheed_sikandarabad(demand):
    row = demand.loc["Shaheed Sikandarabad"]
    assert row["pbs_district"] == "Surab"
    assert row["population_2023"] == 279_038
    assert row["tubewells_total"] == 6_760
    assert row["pct_individually_owned"] == 95.6


def test_lehri_and_sibi_share_one_block(demand):
    lehri, sibi = demand.loc["Lehri"], demand.loc["Sibi"]
    assert lehri["shares_pbs_figures_with"] == sibi["shares_pbs_figures_with"] == "Lehri+Sibi"
    for column in ("population_2023", "tubewells_total", "pct_individually_owned"):
        assert lehri[column] == sibi[column]
    assert sibi["pop_density_per_km2"] == pytest.approx(224_148 / SIBI_BLOCK_AREA_KM2, abs=0.01)
    assert sibi["tubewells_per_100_km2"] == pytest.approx(2_400 / SIBI_BLOCK_AREA_KM2 * 100, abs=0.01)


def test_only_sibi_and_lehri_share_figures(demand):
    assert sorted(demand.index[demand["shares_pbs_figures_with"].notna()]) == ["Lehri", "Sibi"]


def test_sohbatpur_tubewells_are_estimated_and_flagged(demand):
    assert demand.loc["Sohbatpur", "tubewells_total"] == SOHBATPUR_ESTIMATE
    assert demand.index[demand["tubewells_estimated"] == 1].tolist() == ["Sohbatpur"]


def test_sohbatpur_ownership_stays_empty_never_zero(demand):
    assert pd.isna(demand.loc["Sohbatpur", "pct_individually_owned"])
    assert demand["pct_individually_owned"].dropna().min() > 0


def test_ownership_matches_table_8_12(demand):
    raw = pd.read_csv(config.OWNERSHIP_CSV).dropna().set_index("district")["pct_individually_owned"]
    stored = demand.set_index("pbs_district")["pct_individually_owned"].dropna()
    stored = stored[~stored.index.duplicated()]
    assert stored.sort_index().equals(raw.sort_index())


def test_provincial_ownership_share_is_the_published_figure():
    raw = pd.read_csv(config.OWNERSHIP_CSV)
    share = raw["owned_individually"].sum() / raw["private_tubewells_total"].sum() * 100
    assert share == pytest.approx(91.9, abs=0.05)


def test_total_area_is_the_verified_map_figure(demand):
    assert demand["area_km2_map"].sum() == pytest.approx(config.MAP_TOTAL_AREA_KM2, abs=1)


def test_notes_list_the_boundary_mismatches_and_the_ownership_decision(output_folder):
    notes = (output_folder / "demand_data_notes.md").read_text(encoding="utf-8")
    for district in BOUNDARY_MISMATCH_DISTRICTS:
        assert f"{district} (map" in notes
    assert "never added to the tubewell count" in notes


def test_misspelt_district_in_ownership_file_stops_the_script(tmp_path):
    table = pd.read_csv(config.OWNERSHIP_CSV)
    table["district"] = table["district"].replace("Kalat", "Kalatt")
    path = tmp_path / "ownership.csv"
    table.to_csv(path, index=False)
    with pytest.raises(AssertionError, match="ownership missing for"):
        run_script(tmp_path, ownership=path)


# --- Rows for the database ---

def test_rows_are_in_district_id_order_with_the_contract_columns():
    rows = clean.build_demand_rows()
    assert rows.columns.tolist() == clean.DEMAND_COLUMNS
    assert rows["district_id"].tolist() == list(range(1, 36))
    assert pd.api.types.is_integer_dtype(rows["tubewells_total"])


def test_missing_file_says_which_command_creates_it(tmp_path):
    with pytest.raises(clean.DataValidationError, match="python -m scripts.prepare_demand_data"):
        clean.build_demand_rows(tmp_path / "no_such_file.csv")


def test_demand_file_without_a_district_stops_the_load(tmp_path):
    path = tmp_path / "demand.csv"
    pd.read_csv(config.DEMAND_CSV).iloc[1:].to_csv(path, index=False)
    with pytest.raises(clean.DataValidationError, match="district names differ"):
        clean.build_demand_rows(path)


@pytest.mark.parametrize("district, column, value, message", [
    ("Awaran", "population_2023", None, "empty population or tubewell figures"),
    ("Awaran", "population_2023", 1, "population total"),
    ("Awaran", "tubewells_total", 99_999, "tubewell total"),
    ("Awaran", "pct_individually_owned", None, "no ownership figure"),
    ("Sohbatpur", "pct_individually_owned", 0.0, "no ownership figure"),
    ("Awaran", "tubewells_estimated", 1, "estimated tubewells"),
])
def test_wrong_demand_figure_stops_the_load(tmp_path, district, column, value, message):
    table = pd.read_csv(config.DEMAND_CSV).set_index("district")
    table.loc[district, column] = value
    path = tmp_path / "demand.csv"
    table.reset_index().to_csv(path, index=False)
    with pytest.raises(clean.DataValidationError, match=message):
        clean.build_demand_rows(path)

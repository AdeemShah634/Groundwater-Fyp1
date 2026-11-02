"""
prepare_demand_data.py
----------------------
Builds ONE clean district table of "demand" data (population + tubewells)
that lines up exactly with the district map used everywhere else in the project.

Inputs (official PBS sources, already converted to CSV):
  - balochistan_population_census_2023.csv   (PBS 7th Population & Housing Census 2023, Table 1)
  - balochistan_tubewells_agri_census_2024.csv (PBS Agricultural Census 2024, Balochistan Table 8.11)
  - balochistan_tubewell_ownership_agri_census_2024.csv (PBS Agricultural Census 2024, Balochistan Table 8.12)
  - balochistan_districts.geojson             (the project's district boundary map, FAO GAUL 2024)

Output:
  - demand_by_district.csv   one row per MAP district, ready for the risk index
  - demand_data_notes.md     every decision explained (for the report / viva)

The five known problems are handled here, the same way every run:
  1. PBS has 34 districts; the map may have 35 (Hub is counted inside Lasbela by PBS).
     -> Lasbela + Hub are treated as ONE block: densities are calculated for the
        combined block and given to both map districts; the note says so.
  2. Sohbatpur has no tubewell figure in PBS ("-").
     -> Estimated from its parent district Jaffarabad's tubewell density x Sohbatpur's
        map area, and flagged tubewells_estimated = 1. Never treated as zero.
  3. PBS power-type columns (electric/solar/diesel) add up to MORE than the total.
     -> Only tubewells_total is used. Power-type columns are not carried forward.
  4. PBS area for some districts looks wrong (e.g. Surab 762 km2).
     -> Every area is calculated from the map polygons. PBS area is kept only for
        comparison, and big differences are listed in the notes.
  5. Population (2023) and tubewells (2024) are single snapshots.
     -> population_year and tubewell_year columns make this explicit; they are
        used as fixed "extraction pressure" inputs, never as a time series.

Table 8.12 counts the SAME tubewells as Table 8.11, split by owner. Only its
pct_individually_owned column is read, so no tubewell can be counted twice.

Run from the project root (file locations come from core/config.py):
    python -m scripts.prepare_demand_data
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

from core import config

# ---------------------------------------------------------------------------
# District name matching
# ---------------------------------------------------------------------------
# Different sources spell some districts differently. Every spelling we know of
# is mapped to ONE standard name (the PBS spelling). Add a line here if the
# script reports an unmatched name.
ALIASES = {
    "qilaabdullah": "killaabdullah",
    "qillaabdullah": "killaabdullah",
    "killaabdulla": "killaabdullah",
    "qilasaifullah": "killasaifullah",
    "qillasaifullah": "killasaifullah",
    "bolan": "kachhi",
    "kachi": "kachhi",
    "lasbella": "lasbela",
    "lasbila": "lasbela",
    "turbat": "kech",
    "kechturbat": "kech",
    "chaghi": "chagai",
    "shirani": "sherani",
    "musakhail": "musakhel",
    "musakhil": "musakhel",
    "noshki": "nushki",
    "panjgoor": "panjgur",
    "jhalmagasi": "jhalmagsi",
    "jafarabad": "jaffarabad",
    "naseerabad": "nasirabad",
    "tamboo": "nasirabad",
    "harnay": "harnai",
    "deragbugti": "derabugti",
    "hubchowki": "hub",
    "sorab": "surab",
    "shaheedsikandarabad": "surab",   # official district name; headquarters Surab (PBS calls it Surab)
    "sikandarabad": "surab",
}

# PBS counts these map districts inside one PBS district. They share that PBS block's figures.
#   Hub   -> counted inside Lasbela by PBS (only matters if the map shows Hub separately)
#   Lehri -> counted inside Sibi by PBS (the map shows Lehri separately)
COMBINED_BLOCKS = {"lasbela": ["lasbela", "hub"], "sibi": ["sibi", "lehri"]}

# Sohbatpur was carved out of Jaffarabad; its missing tubewell figure is
# estimated from Jaffarabad's density.
TUBEWELL_PROXY = {"sohbatpur": "jaffarabad"}

NAME_KEYS = ["gaul2_name", "ADM2_NAME", "ADM2_EN", "NAME_2", "district", "District", "name", "NAME"]


def norm(name: str) -> str:
    """Lower-case, drop the word 'district' and anything that is not a letter, apply aliases."""
    key = re.sub(r"district", "", str(name).lower())
    key = re.sub(r"[^a-z]", "", key)
    return ALIASES.get(key, key)


# ---------------------------------------------------------------------------
# Area from the map polygons (no extra libraries needed)
# ---------------------------------------------------------------------------
EARTH_RADIUS_KM = 6371.0088


def ring_area_km2(ring):
    """Area of one polygon ring on a sphere, in km2 (accurate to well under 1% at district size)."""
    total = 0.0
    n = len(ring)
    for i in range(n):
        lon1, lat1 = ring[i][0], ring[i][1]
        lon2, lat2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        total += math.radians(lon2 - lon1) * (2 + math.sin(math.radians(lat1)) + math.sin(math.radians(lat2)))
    return abs(total * EARTH_RADIUS_KM ** 2 / 2.0)


def geometry_area_km2(geom):
    """Outer rings minus holes, for Polygon and MultiPolygon."""
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    area = 0.0
    for poly in polys:
        area += ring_area_km2(poly[0])
        for hole in poly[1:]:
            area -= ring_area_km2(hole)
    return area


def load_map(path):
    gj = json.loads(Path(path).read_text(encoding="utf-8"))
    feats = gj["features"]
    props = feats[0]["properties"]
    key = next((k for k in NAME_KEYS if k in props), None)
    if key is None:
        sys.exit(f"Could not find the district-name field. Fields available: {list(props)}. "
                 f"Add the right one to NAME_KEYS.")
    rows = {}
    for f in feats:
        name = f["properties"][key]
        k = norm(name)
        rows.setdefault(k, {"district": name, "area_km2_map": 0.0})
        rows[k]["area_km2_map"] += geometry_area_km2(f["geometry"])  # same district split into pieces
    return pd.DataFrame([{"key": k, **v} for k, v in rows.items()]), key


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--geojson", default=config.DISTRICTS_GEOJSON)
    ap.add_argument("--population", default=config.POPULATION_CSV)
    ap.add_argument("--tubewells", default=config.TUBEWELLS_CSV)
    ap.add_argument("--ownership", default=config.OWNERSHIP_CSV)
    ap.add_argument("--outdir", default=config.PROCESSED_DIR)
    a = ap.parse_args()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)

    m, name_key = load_map(a.geojson)
    pop = pd.read_csv(a.population)
    tw = pd.read_csv(a.tubewells)
    own = pd.read_csv(a.ownership)
    pop["key"] = pop["district"].map(norm)
    tw["key"] = tw["district"].map(norm)
    own["key"] = own["district"].map(norm)

    # --- 1. name matching -------------------------------------------------
    block_members = {mem for mems in COMBINED_BLOCKS.values() for mem in mems}
    map_keys = set(m.key)
    pbs_keys = set(pop.key)
    unmatched_map = sorted(k for k in map_keys - pbs_keys if k not in block_members)
    unmatched_pbs = sorted(pbs_keys - map_keys - set(COMBINED_BLOCKS))
    if unmatched_map or unmatched_pbs:
        print("NAME MISMATCH - fix ALIASES at the top of this script, then run again.")
        print("  On the map but not in PBS:", [m.set_index('key').district[k] for k in unmatched_map])
        print("  In PBS but not on the map:", unmatched_pbs)
        sys.exit(1)

    # PBS block each map district belongs to (Hub -> Lasbela block)
    def block_of(k):
        for block, mems in COMBINED_BLOCKS.items():
            if k in mems:
                return block
        return k

    m["pbs_block"] = m.key.map(block_of)
    block_area = m.groupby("pbs_block").area_km2_map.sum()

    # --- 3. only tubewells_total ------------------------------------------
    pbs = pop[["key", "district", "area_sq_km", "population_2023"]].rename(
        columns={"district": "pbs_district", "area_sq_km": "area_km2_pbs"})
    pbs = pbs.merge(tw[["key", "tubewells_total"]], on="key", how="left")
    pbs = pbs.merge(own[["key", "pct_individually_owned"]], on="key", how="left")
    pbs["block_area_km2_map"] = pbs.key.map(block_area)

    # --- 2. Sohbatpur estimate --------------------------------------------
    pbs["tubewells_estimated"] = 0
    for target, parent in TUBEWELL_PROXY.items():
        row = pbs.key == target
        if row.any() and pbs.loc[row, "tubewells_total"].isna().all():
            p = pbs[pbs.key == parent].iloc[0]
            density = p.tubewells_total / p.block_area_km2_map
            pbs.loc[row, "tubewells_total"] = round(density * pbs.loc[row, "block_area_km2_map"].iloc[0])
            pbs.loc[row, "tubewells_estimated"] = 1

    # --- 4. densities from MAP area (combined block for Lasbela + Hub) ----
    pbs["pop_density_per_km2"] = pbs.population_2023 / pbs.block_area_km2_map
    pbs["tubewells_per_100_km2"] = pbs.tubewells_total / pbs.block_area_km2_map * 100
    pbs["tubewells_per_10k_people"] = pbs.tubewells_total / pbs.population_2023 * 10000

    # Give every map district the figures of its PBS block
    pbs_idx = pbs.set_index("key")
    res = m.copy()
    for col in ["pbs_district", "area_km2_pbs", "population_2023", "tubewells_total", "tubewells_estimated",
                "pop_density_per_km2", "tubewells_per_100_km2", "tubewells_per_10k_people",
                "pct_individually_owned"]:
        res[col] = res.pbs_block.map(pbs_idx[col])

    # --- 5. snapshot years ------------------------------------------------
    res["population_year"] = 2023
    res["tubewell_year"] = 2024
    res["shares_pbs_figures_with"] = res.apply(
        lambda r: "+".join(m[m.pbs_block == r.pbs_block].district) if (m.pbs_block == r.pbs_block).sum() > 1 else "",
        axis=1)

    res = res.drop(columns=["key"]).sort_values("district")
    for c in ["area_km2_map", "pop_density_per_km2", "tubewells_per_100_km2", "tubewells_per_10k_people"]:
        res[c] = res[c].round(2)
    cols = ["district", "pbs_district", "area_km2_map", "area_km2_pbs", "population_2023", "tubewells_total",
            "pop_density_per_km2", "tubewells_per_100_km2", "tubewells_per_10k_people",
            "tubewells_estimated", "shares_pbs_figures_with", "pct_individually_owned",
            "population_year", "tubewell_year"]
    res[cols].to_csv(out / "demand_by_district.csv", index=False, lineterminator="\n")

    # --- checks -------------------------------------------------------------
    assert res.district.is_unique, "a map district appears twice"
    assert res.population_2023.notna().all(), "population missing for a district"
    assert res.tubewells_total.notna().all(), "tubewells missing for a district"
    assert len(res) == len(m), "row count differs from the map"
    no_ownership = res.loc[res.pct_individually_owned.isna(), "district"].map(norm)
    assert set(no_ownership) == set(TUBEWELL_PROXY), f"ownership missing for: {sorted(no_ownership)}"

    # --- notes ---------------------------------------------------------------
    blocks = res[res.shares_pbs_figures_with != ""]
    res["block_area"] = res.pbs_block.map(block_area)
    big_diff = res[(res.block_area - res.area_km2_pbs).abs() / res.block_area > 0.2]
    est = res[res.tubewells_estimated == 1]
    lines = [
        "# Demand data notes",
        "",
        f"Map districts: {len(res)} (name field: `{name_key}`). PBS districts: {len(pop)}.",
        "",
        "## Sources",
        "- Population: Pakistan Bureau of Statistics, 7th Population & Housing Census 2023, Table 1 (Balochistan districts).",
        "- Tubewells: Pakistan Bureau of Statistics, Agricultural Census 2024, Balochistan Table 8.11 "
        "(Tubewells and Lift Pumps by Type of Operating Power).",
        "- Tubewell ownership: Pakistan Bureau of Statistics, Agricultural Census 2024, Balochistan Table 8.12 "
        "(Private Tubewells and Lift Pumps by Type of Ownership).",
        "",
        "## Decisions",
        "1. **Districts combined by PBS:** " + (", ".join(sorted(set(blocks.shares_pbs_figures_with))) or "none") +
        ". PBS reports these as one district, so their densities are calculated over the combined map area "
        "and the same values are used for each. Absolute counts shown are for the combined block.",
        "2. **Estimated tubewells:** " + (", ".join(est.district) or "none") +
        ". PBS gives no figure; estimated from the parent district's tubewells per km2 times the district's "
        "map area, flagged `tubewells_estimated = 1`.",
        "3. **Only total tubewells are used.** PBS power-type columns (electric, solar, diesel) add up to more "
        "than the total, so they are not used.",
        "4. **Areas come from the map polygons**, not from PBS. Districts where PBS area differs by more than "
        "20%: " + (", ".join(f"{r.district} (map {r.block_area:,.0f} vs PBS {r.area_km2_pbs:,.0f} km2)"
                              for r in big_diff.itertuples()) or "none") + ".",
        "5. **Snapshots:** population is 2023, tubewells are 2024. Used as fixed extraction-pressure inputs, "
        "not as a time series.",
        "6. **Ownership is context only.** Table 8.12 counts the same tubewells as Table 8.11, so it is never added "
        "to the tubewell count; only `pct_individually_owned` is carried forward. Districts combined by PBS share "
        "the block's percentage. Districts with no figure stay empty, never zero: " +
        ", ".join(res.loc[res.pct_individually_owned.isna(), "district"]) + ".",
    ]
    (out / "demand_data_notes.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print(f"OK: {len(res)} districts written to {out/'demand_by_district.csv'}")
    print(f"Combined blocks: {sorted(set(blocks.shares_pbs_figures_with)) or 'none'}")
    print(f"Estimated tubewells: {list(est.district) or 'none'}")
    print(f"Area differences >20% vs PBS: {list(big_diff.district) or 'none'}")
    print(f"No ownership figure: {list(res.loc[res.pct_individually_owned.isna(), 'district'])}")


if __name__ == "__main__":
    main()

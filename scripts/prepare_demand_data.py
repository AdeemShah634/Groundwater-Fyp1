# Matches the census districts to the map districts and writes demand_by_district.csv.

import argparse
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

from core import config

# The census calls this district Surab.
ALIASES = {"shaheedsikandarabad": "surab"}

# The census counts Sibi and Lehri as one district.
COMBINED_BLOCKS = {"sibi": ["sibi", "lehri"]}

# The census has no tubewell number for Sohbatpur, so it is estimated from Jaffarabad.
TUBEWELL_PROXY = {"sohbatpur": "jaffarabad"}


def norm(name: str) -> str:
    key = re.sub(r"district", "", str(name).lower())
    key = re.sub(r"[^a-z]", "", key)
    return ALIASES.get(key, key)


EARTH_RADIUS_KM = 6371.0088


# The area inside a border line on the round Earth.
def ring_area_km2(ring):
    total = 0.0
    n = len(ring)
    for i in range(n):
        lon1, lat1 = ring[i][0], ring[i][1]
        lon2, lat2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        total += math.radians(lon2 - lon1) * (2 + math.sin(math.radians(lat1)) + math.sin(math.radians(lat2)))
    return abs(total * EARTH_RADIUS_KM ** 2 / 2.0)


def geometry_area_km2(geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    area = 0.0
    for poly in polys:
        area += ring_area_km2(poly[0])
        for hole in poly[1:]:
            area -= ring_area_km2(hole)
    return area


def load_map(path):
    rows = {}
    for f in json.loads(Path(path).read_text(encoding="utf-8"))["features"]:
        name = f["properties"]["district"]
        k = norm(name)
        rows.setdefault(k, {"district": name, "area_km2_map": 0.0})
        rows[k]["area_km2_map"] += geometry_area_km2(f["geometry"])
    return pd.DataFrame([{"key": k, **v} for k, v in rows.items()])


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

    m = load_map(a.geojson)
    pop = pd.read_csv(a.population)
    tw = pd.read_csv(a.tubewells)
    own = pd.read_csv(a.ownership)
    pop["key"] = pop["district"].map(norm)
    tw["key"] = tw["district"].map(norm)
    own["key"] = own["district"].map(norm)

    block_members = {mem for mems in COMBINED_BLOCKS.values() for mem in mems}
    map_keys = set(m.key)
    pbs_keys = set(pop.key)
    unmatched_map = sorted(k for k in map_keys - pbs_keys if k not in block_members)
    unmatched_pbs = sorted(pbs_keys - map_keys - set(COMBINED_BLOCKS))
    if unmatched_map or unmatched_pbs:
        sys.exit(f"These district names have no match: {unmatched_map + unmatched_pbs}. Add them to ALIASES in "
                 "scripts/prepare_demand_data.py.")

    def block_of(k):
        for block, mems in COMBINED_BLOCKS.items():
            if k in mems:
                return block
        return k

    m["pbs_block"] = m.key.map(block_of)
    block_area = m.groupby("pbs_block").area_km2_map.sum()

    pbs = pop[["key", "district", "area_sq_km", "population_2023"]].rename(
        columns={"district": "pbs_district", "area_sq_km": "area_km2_pbs"})
    pbs = pbs.merge(tw[["key", "tubewells_total"]], on="key", how="left")
    pbs = pbs.merge(own[["key", "pct_individually_owned"]], on="key", how="left")
    pbs["block_area_km2_map"] = pbs.key.map(block_area)

    pbs["tubewells_estimated"] = 0
    for target, parent in TUBEWELL_PROXY.items():
        row = pbs.key == target
        if row.any() and pbs.loc[row, "tubewells_total"].isna().all():
            p = pbs[pbs.key == parent].iloc[0]
            density = p.tubewells_total / p.block_area_km2_map
            pbs.loc[row, "tubewells_total"] = round(density * pbs.loc[row, "block_area_km2_map"].iloc[0])
            pbs.loc[row, "tubewells_estimated"] = 1

    pbs["pop_density_per_km2"] = pbs.population_2023 / pbs.block_area_km2_map
    pbs["tubewells_per_100_km2"] = pbs.tubewells_total / pbs.block_area_km2_map * 100
    pbs["tubewells_per_10k_people"] = pbs.tubewells_total / pbs.population_2023 * 10000

    pbs_idx = pbs.set_index("key")
    res = m.copy()
    for col in ["pbs_district", "area_km2_pbs", "population_2023", "tubewells_total", "tubewells_estimated",
                "pop_density_per_km2", "tubewells_per_100_km2", "tubewells_per_10k_people",
                "pct_individually_owned"]:
        res[col] = res.pbs_block.map(pbs_idx[col])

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

    assert res.district.is_unique, "a map district appears twice"
    assert res.population_2023.notna().all(), "population missing for a district"
    assert res.tubewells_total.notna().all(), "tubewells missing for a district"
    assert len(res) == len(m), "row count differs from the map"
    no_ownership = res.loc[res.pct_individually_owned.isna(), "district"].map(norm)
    assert set(no_ownership) == set(TUBEWELL_PROXY), f"ownership missing for: {sorted(no_ownership)}"

    print(f"OK: {len(res)} districts written to {out/'demand_by_district.csv'}")


if __name__ == "__main__":
    main()

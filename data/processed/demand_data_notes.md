# Demand data notes

Map districts: 35 (name field: `district`). PBS districts: 34.

## Sources
- Population: Pakistan Bureau of Statistics, 7th Population & Housing Census 2023, Table 1 (Balochistan districts).
- Tubewells: Pakistan Bureau of Statistics, Agricultural Census 2024, Balochistan Table 8.11 (Tubewells and Lift Pumps by Type of Operating Power).
- Tubewell ownership: Pakistan Bureau of Statistics, Agricultural Census 2024, Balochistan Table 8.12 (Private Tubewells and Lift Pumps by Type of Ownership).

## Decisions
1. **Districts combined by PBS:** Lehri+Sibi. PBS reports these as one district, so their densities are calculated over the combined map area and the same values are used for each. Absolute counts shown are for the combined block.
2. **Estimated tubewells:** Sohbatpur. PBS gives no figure; estimated from the parent district's tubewells per km2 times the district's map area, flagged `tubewells_estimated = 1`.
3. **Only total tubewells are used.** PBS power-type columns (electric, solar, diesel) add up to more than the total, so they are not used.
4. **Areas come from the map polygons**, not from PBS. Districts where PBS area differs by more than 20%: Kalat (map 10,193 vs PBS 7,654 km2), Kharan (map 8,227 vs PBS 14,958 km2), Killa Abdullah (map 2,946 vs PBS 3,553 km2), Killa Saifullah (map 12,374 vs PBS 6,831 km2), Mastung (map 4,717 vs PBS 3,308 km2), Shaheed Sikandarabad (map 3,712 vs PBS 762 km2), Sherani (map 3,053 vs PBS 4,310 km2), Zhob (map 11,961 vs PBS 15,987 km2).
5. **Snapshots:** population is 2023, tubewells are 2024. Used as fixed population and tubewell figures, not as a time series.
6. **Ownership is context only.** Table 8.12 counts the same tubewells as Table 8.11, so it is never added to the tubewell count; only `pct_individually_owned` is carried forward. Districts combined by PBS share the block's percentage. Districts with no figure stay empty, never zero: Sohbatpur.

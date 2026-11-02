# Part 04 — Trends, rainfall deficit & evidence test
Completed: 3 November 2026 · Supervisor meeting: not yet recorded

## Goal
Measure how groundwater and rainfall have changed in each district, how dry the latest 12 months were, and whether districts with more extraction are losing groundwater faster. This provides the depletion rate and rainfall deficit for the composite risk index in Part 6 (Objective 4), and the evidence test that Part 6 and the final report rely on.

## What was built

| File | Purpose |
|---|---|
| `core/analysis.py` | The trends, rainfall deficit, evidence tests, the wording rule and the report. Tables go in, tables come out; no database code |
| `core/plots.py` | Draws the scatter charts and saves them as PNG files. No calculations |
| `core/db.py` (changed) | Adds the `trends` and `evidence_tests` tables and their read functions. A rebuild now calculates and restores them, and compares what was stored with what was calculated |
| `core/config.py` (changed) | Adds the significance level, variable and test names, the 8 boundary-mismatch districts, size words, the over-extraction sentence, chart settings and new paths |
| `requirements.txt` (changed) | Adds SciPy, pymannkendall and matplotlib, all listed in CLAUDE.md section 4 |
| `CLAUDE.md` (changed) | Section 3 now names whole-year totals as the rainfall measure for test 3, added with Syed's approval after the part was finished |
| `docs/reports/part-04-trends.md` | The trend report, written by `core/analysis.py` |
| `docs/figures/part-04-*.png` | Five charts, 409 KB in total |
| `tests/test_analysis.py` | 75 tests needing no database |
| `tests/test_db.py` (changed) | 8 more tests of the stored tables |
| `tests/test_demand.py` (changed) | Now uses the 8-district list from `core/config.py` instead of its own copy |

### Tables created

| Table | One row per | Rows | Columns |
|---|---|---|---|
| `trends` | district × measure | 105 (35 × 3) | `district_id`, `variable`, `sen_slope_mm_per_year`, `mk_p_value`, `trend`. Primary key: `district_id`, `variable` |
| `evidence_tests` | test | 8 | `test_name`, `n_districts`, `spearman_rho`, `p_value`, `excludes_boundary_mismatch`. Primary key: `test_name`, `excludes_boundary_mismatch` |

The three values of `variable` are:

| Value | Calculated from | Meaning of the slope |
|---|---|---|
| `groundwater` | Monthly storage, Seasonal Mann-Kendall test | mm of stored water per year |
| `rainfall_annual` | 12-month totals, Mann-Kendall test | How many mm the 12-month total changes each year |
| `rainfall_monthly` | Monthly totals, Seasonal Mann-Kendall test | How many mm a typical month's total changes each year |

## How to run it
Run from the project root, with Docker Desktop running.
```powershell
.\.venv\Scripts\python.exe -m core.analysis
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
```

## Results

### Trends

| Measure | Result |
|---|---|
| Groundwater, Seasonal Mann-Kendall | 21 significant falls, 4 significant rises, 10 no significant trend |
| Groundwater, corrected for neighbouring months being alike | 10 significant falls, 0 significant rises. The count ranges from 9 to 12 falls and 0 to 1 rises across the 12 possible starting months |
| Fastest falls (mm/year) | Sherani -1.034, Killa Abdullah -0.472, Pishin -0.462, Zhob -0.449, Ziarat -0.396 |
| Largest rises (mm/year) | Lasbela +0.101, Awaran +0.077, Khuzdar +0.042 |
| Middle district's slope | -0.049 mm/year |
| Size of the fastest fall | Sherani loses about 24 mm over 23.3 years, while its storage ranged from 492 to 603 mm |
| Effect of leaving out the GRACE gap months | No slope changes by more than 0.046 mm/year |
| Rainfall, whole-year totals | 0 significant falls, 7 significant rises, 28 no significant trend |
| Rainfall, monthly slope | 0 significant falls, 9 significant rises, 26 no significant trend |

Sherani's fall is large for this dataset, but small compared with its own year-to-year swings. Trends in this data are small compared with the size of the store.

### Rainfall deficit

| Measure | Result |
|---|---|
| Window | June 2025 to May 2026, against the same window in each of the 23 years of the record |
| Driest against its own history | Panjgur, percentile 32.6 |
| Wettest against its own history | Jhal Magsi and Kachhi, percentile 89.1 |
| Below the middle of their own record | 5 of 35 districts |

The latest 12 months were not unusually dry anywhere. This value goes into Part 6 as a score.

### Evidence test

| Test | rho | p-value | Districts | Result |
|---|---:|---:|---:|---|
| 1. Groundwater slope vs tubewells per 100 km² | -0.447 | 0.007 | 35 | Moderate negative, significant |
| 1. Same, without the 8 boundary-mismatch districts | -0.420 | 0.029 | 27 | Moderate negative, significant |
| 2. Groundwater slope vs population per km² | -0.105 | 0.547 | 35 | Weak negative, not significant |
| 3. Groundwater slope vs rainfall slope, whole-year totals (decides test 3) | +0.550 | <0.001 | 35 | Strong positive, significant |
| 3. Groundwater slope vs rainfall slope, monthly (shown for comparison) | +0.134 | 0.443 | 35 | Weak positive, not significant |

**Conclusion, chosen by the tested rule from these numbers:** districts with more tubewells tend to be losing groundwater faster, but whole-year rainfall shows a matching pattern as well. The rule in CLAUDE.md section 3 therefore does not allow the over-extraction sentence, and this test cannot single out either link.

### Geography check

| Check | rho | p-value | Result |
|---|---:|---:|---|
| Groundwater slope vs latitude | -0.855 | <0.001 | Strong negative, significant |
| Tubewells per 100 km² vs latitude | +0.501 | 0.002 | Strong positive, significant |
| Groundwater slope vs tubewells, latitude held fixed | -0.042 | 0.815 | Weak negative, not significant |

Groundwater trends follow a north-south line very closely, and tubewells are denser in the north. Among districts at similar north-south positions the tubewell link is no longer significant. This test cannot tell a tubewell effect from any other difference between north and south. It does not show that tubewells have no effect.

### One-off checks, run once and not kept in the code

| Check | Result |
|---|---|
| Whole-year rainfall with calendar years 2004-2025 instead of June-May | rho +0.631, p < 0.001 |
| Whole-year rainfall without the 8 boundary-mismatch districts | rho +0.538, p = 0.004, 27 districts |
| Test 1 without Sohbatpur (estimated figure) | rho -0.427, p = 0.012, 34 districts |
| Test 1 without Lehri (shares Sibi's figure) | rho -0.436, p = 0.010, 34 districts |
| Tubewells vs whole-year rainfall slope | rho -0.153, p = 0.380. They are separate patterns |
| Test 1 with whole-year rainfall held fixed | rho -0.440, p = 0.009. The tubewell link survives rainfall |
| Whole-year rainfall with tubewells held fixed | rho +0.545, p < 0.001. The rainfall link survives tubewells |
| Whole-year rainfall with latitude held fixed | rho +0.723, p < 0.001. Unlike tubewells, the rainfall link survives latitude |
| Rainfall deficit using all rolling 12-month totals instead of the same window | Districts come in a similar order (rho 0.912 between the two percentiles) |

The whole-year result is steady under each change tried, and the wording rule's outcome does not depend on the choice of window.

### Other measures

| Measure | Result |
|---|---|
| `trends` rows / `evidence_tests` rows | 105 / 8 |
| Stored values against a fresh calculation | Exactly identical |
| Slopes and p-values against plain Python calculated by hand | Match for all 35 districts and all 3 measures |
| `python -m core.analysis` / `python -m core.db` | 2.5 seconds / 1.4 seconds |
| Second run of `python -m core.analysis` | Charts and report byte-identical |
| Raw files in `CHECKSUMS.txt` | 9 of 9 match |
| Tests | 164 passed (81 from earlier parts, 83 new) |
| Container restarted | All `trends` and `evidence_tests` rows still present |
| Fresh download from GitHub, in a new environment built from `requirements.txt` | 164 tests passed; 9 of 9 raw fingerprints match; `vulture` clean; no files changed by the run; no `.env` or `.venv` |

### Deliberately broken code, to test the tests

This ran on a temporary copy of the project, never on the real files. The unbroken copy passed all 164 tests before and after.

| Change made temporarily | Caught by |
|---|---|
| Slope reported per month instead of per year | 8 tests failed |
| 12-month windows not ending at the newest month | The window tests failed, and calculating the trends crashed |
| Wording rule forgets that test 1 must be negative | 2 tests failed |
| Wording rule uses the monthly rainfall slope instead of whole-year totals | 3 tests failed |
| Robustness test keeps the 8 districts | 3 tests failed |
| Percentile uses a different formula | 6 tests failed |
| Pearson used instead of Spearman | 8 tests failed |
| Latitude-held-fixed formula has a wrong sign | The hand-worked test failed, and calculating the tests crashed |
| Wrong trends stored in the database | The load's check refused to finish |
| Chart loses its source line | 5 tests failed |

| Dead-code check | Result |
|---|---|
| 1. `vulture` | Clean on `core/`, `scripts/` and `tests/`; `api/` does not exist yet |
| 2. Imports and leftovers | No unused imports, commented-out code or `TODO`s. `print()` remains only in `prepare_demand_data.py`, as accepted in Part 0 |
| 3. Unused files | None; every new file is used by the code, a test or a document |
| 4. Unused dependencies | None. SciPy and pymannkendall are imported by `core/analysis.py`, matplotlib by `core/plots.py` |
| 5. Duplicated logic | SQL is only in `core/db.py`. The 8-district list now exists only in `core/config.py`; a copy in `tests/test_demand.py` was removed. The hand calculations in `tests/test_analysis.py` repeat the method on purpose, to check it independently |
| 6. Obsolete references | None in code. Part 0's records mention Streamlit and 26 districts only to record that none existed |
| Removed | Only the duplicate list above |

## Decisions and why
"Syed" means Syed Adeem Shah chose it directly. "Claude, in approved plan" means Claude proposed it and Syed approved the plan containing it. "Claude, during build" means it was not in the plan, and Syed was told when it was done.

| Decision | Decided by | Reason | Alternative considered |
|---|---|---|---|
| Approve the Part 4 plan | Syed | Required before building | Change the plan |
| Whole-year rainfall totals decide test 3 | Syed, asked by name; Claude recommended it | CLAUDE.md did not say how to calculate "rainfall Sen's slope", and the two ways give opposite answers. It now does, in section 3. In a typical district 57% of the rain falls in its 3 wettest months, which the monthly slope barely reflects. Test 3 exists to rule rainfall out, so it needs a fair measure of rainfall. Chosen after both results were seen, so both are reported. It is the more cautious choice, because it does not allow the over-extraction sentence | The monthly slope, which uses groundwater's method and would have allowed the sentence |
| Store both rainfall measures in `trends` | Claude, in approved plan | The table allows it, and a reader can check both | Store one |
| Compare the latest June-May total with the same window in each year | Claude, in approved plan | Follows the "Septembers vs Septembers" idea of the stress levels, and windows do not overlap | All rolling 12-month totals: 269 overlapping values, which order the districts similarly |
| Do not store the rainfall deficit yet | Claude, in approved plan | CLAUDE.md section 10 has no column for it before `risk_index` in Part 6. `rainfall_deficit_rows` is ready for that part | Add a table not in the contract |
| Add the geography check to the report and `evidence_tests` | Claude, in approved plan | It goes beyond CLAUDE.md, but leaving it out would mislead | List it only as a suggestion |
| Show the corrected test and the gap-free slope in the report only | Claude, in approved plan | The `trends` table keeps to the contract and to the Seasonal test named in CLAUDE.md | Add columns |
| The wording rule also needs test 1 to be negative | Claude, in approved plan | "Losing groundwater faster" means a more negative slope, so a significant positive result would make the sentence false | Use only the two conditions as written |
| Calculate trends and tests inside `load_database` | Claude, in approved plan | A rebuild drops every table, so it must restore these | A separate load command |
| Significance level 0.05; size words at 0.3 and 0.5 | Claude, in approved plan | The usual choices, defined once in `core/config.py` and stated in the report | Other levels |
| Use log scales on the tubewell and population charts | Claude, during build | Values run from 0.4 to about 700, and the test uses ranks, so a log scale shows the same pattern the test sees | A plain scale, which squeezes most points to the left |
| Blue circles and orange squares on charts | Claude, during build | Passed a colour-blindness validator; shape also differs, so they work in black and white | Colour alone |
| Stop if the newest 12-month window has an empty month | Claude, during build | Found by a test: the first version would quietly have used the year before | Skip that window |
| Move the 8-district list to `core/config.py` | Claude, during build | Now used by the code, so it must be defined once | Keep two copies |

## Tests
164 tests pass. The 75 in `tests/test_analysis.py` take their expected values from hand calculation or from plain Python that shares no code with the analysis. Every district's slope and p-value is recalculated from the CSV for all 3 measures, using all 280 months. Spearman's rho is checked against pandas' own calculation, and small hand-worked examples check rho, its p-value and the held-fixed formula. Other tests cover made-up series with a known slope, a yearly cycle that must not count as a trend, a missing month, percentiles worked out by hand, a part-year at the start, an incomplete newest window, every branch of the wording rule, and report and chart requirements. `test_results_recorded_for_the_current_data` fails if the method changes by accident. The 8 new database tests compare stored rows with a fresh calculation, reject duplicates and unknown districts, and prove a failed load keeps the old trends.

## Limitations
- **The groundwater model has no pumping in it.** CLSM has no scheme for groundwater withdrawal. Li and others (2019) report that assimilating GRACE does not make up for this where abstraction is intensive. A result here, strong or weak, is not a direct measure of pumping.
- **Rainfall is already inside the groundwater values.** The model is driven by ECMWF weather data, so some link between rainfall and modelled groundwater is built in. This may partly explain test 3.
- **Districts are smaller than GRACE can separate.** GRACE's effective resolution is about 300 km, and its series are only meaningful over at least about 200,000 km² (Humphrey, Rodell and Eicker). The largest district is 44,468 km² and the province 346,510 km². Differences between districts rest heavily on the model. This limits Objective 2's district-level view, and the supervisor should know it.
- **Districts are not independent.** The typical correlation between two districts' groundwater series is 0.64. The evidence test's p-values assume independence, so they are likely to look stronger than they should.
- **The plain trend test is overconfident.** The `trend` labels in the table can overstate falling districts. Later screens and reports must not show them without this caveat.
- **The rainfall measure was chosen after seeing both results.** The report says so and shows both.
- **Demand data are snapshots** (2023 and 2024), compared with trends from 2003. They cannot show when tubewells were added.
- **Shared and estimated figures remain in the test.** Lehri and Sibi share one PBS figure, and Sohbatpur's is an estimate. Removing either changes test 1 little; see the one-off checks.
- **The newest month is unproven.** May 2026 is flagged `unverified_completeness` and is included. It holds about 2.1% of a typical district's latest 12-month rain, so its effect on the deficit is small.
- **v3 files are not handled yet.** Part 4 uses every non-empty value and does not leave out months flagged `incomplete`. `rainfall_deficit_rows` stops if the newest window has an empty month. Part 7 must decide how to treat these.
- **The corrected test depends a little on the starting month,** and leaves out the newest part-year.
- **The one-off checks are not in the code,** so they do not rerun when the data changes.

## Demo script (5 minutes max)
1. Run `.\.venv\Scripts\python.exe -m core.analysis`. Open `docs/reports/part-04-trends.md` and read the Summary.
2. Run `docker compose exec db psql -U groundwater -d groundwater -c "SELECT d.name, ROUND(t.sen_slope_mm_per_year::numeric, 3) AS mm_per_year, t.trend FROM trends t JOIN districts d USING (district_id) WHERE t.variable = 'groundwater' ORDER BY t.sen_slope_mm_per_year LIMIT 5;"` and show the five fastest falls. Say that these are stored water in mm, averaged over whole districts.
3. Run `docker compose exec db psql -U groundwater -d groundwater -c "SELECT test_name, excludes_boundary_mismatch AS without_8, n_districts, ROUND(spearman_rho::numeric, 3) AS rho, ROUND(p_value::numeric, 4) AS p FROM evidence_tests ORDER BY test_name;"` and show the eight results.
4. Open `docs/figures/part-04-tubewells.png`, then `part-04-rainfall-annual.png`, then `part-04-latitude.png`. Explain that tubewells match, rainfall also matches, and both tubewells and groundwater trends follow a north-south line, so the test cannot single out extraction.
5. Run `.\.venv\Scripts\python.exe -m pytest -q` and show 164 passed.

## Connections
- **Uses from earlier parts:** `combined_monthly.csv` and `split_combined` from Part 1; the district shapes, `core/db.py` and the Docker database from Part 2; `demand_by_district.csv` and `build_demand_rows` from Part 3.
- **Provides to later parts:** `monthly_matrix` and the `trends` table, for the depletion score in Part 6; `rainfall_deficit_rows`, for the rainfall deficit score in Part 6; the evidence results, for Part 6 and the final report; `core/plots.py`, for Part 6's figures and Part 11's PDFs; the requirement that any screen showing `trend` labels carries the caveat, for Parts 9 to 11.

## Sources
- Li and others (2019), Global GRACE data assimilation for groundwater and drought monitoring: advances and challenges, Water Resources Research 55(9), 7564-7586: https://doi.org/10.1029/2018WR024618
- GLDAS-2.2 dataset description: https://developers.google.com/earth-engine/datasets/catalog/NASA_GLDAS_V022_CLSM_G025_DA1D
- Humphrey, Rodell and Eicker, Using satellite-based terrestrial water storage data: a review (preprint, pages 5-6, 9 and 12): https://ntrs.nasa.gov/api/citations/20230001360/downloads/Rodell-Humphrey22_preprint2.pdf
- Hirsch and Slack (1984), A nonparametric trend test for seasonal data with serial dependence, Water Resources Research 20(6), 727-732: https://doi.org/10.1029/WR020i006p00727

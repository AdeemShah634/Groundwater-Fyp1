# Part 03 — Demand data
Completed: 2 November 2026 · Supervisor meeting: not yet recorded

## Goal
Add official population and tubewell figures for every map district to the database. This completes the demand part of Objective 1, and provides the inputs for the extraction-pressure score in Part 6 (Objective 4) and the evidence test in Part 4.

## What was built

| File | Purpose |
|---|---|
| `scripts/prepare_demand_data.py` (changed) | Also reads `pct_individually_owned` from Table 8.12; file locations now come from `core/config.py`; output line endings fixed; out-of-date run command corrected |
| `data/processed/demand_by_district.csv` | One row per map district (35), the input to the database table |
| `data/processed/demand_data_notes.md` | Every data decision, written by the script on each run |
| `core/clean.py` (changed) | Adds `build_demand_rows`, which checks the file and prepares its rows for the database |
| `core/db.py` (changed) | Adds the `demand` table and `read_demand`; the load and its check now include demand |
| `core/config.py` (changed) | Adds `DEMAND_CSV` |
| `.gitattributes` (changed) | Keeps `data/processed/*.md` byte-identical on every computer |
| `tests/test_demand.py` | 23 tests of the script's output and the row checks, needing no database |
| `tests/test_db.py` (changed) | 6 more tests of the stored table |

### Table created

| Table | One row per | Rows | Columns |
|---|---|---|---|
| `demand` | district | 35 | `district_id` (primary key, foreign key to `districts`), `population_2023`, `tubewells_total`, `pop_density_per_km2`, `tubewells_per_100_km2`, `tubewells_estimated`, `shares_pbs_figures_with`, `pct_individually_owned` |

## How to run it
Run from the project root, with Docker Desktop running.
```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_demand_data
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
```

## Results

| Measure | Result |
|---|---|
| `demand` rows | 35, one per map district |
| Population, each PBS district counted once | 14,894,402, equal to the PBS total |
| Tubewells, each PBS district counted once, without the estimate | 147,476; the PBS printed total is 147,477 (rounding in PBS's own table) |
| Tubewells with Sohbatpur's estimate | 147,521 |
| Sohbatpur estimate | 45 tubewells (Jaffarabad 98 ÷ 1,703.72 km² × Sohbatpur 788.21 km² = 45.3), flagged `tubewells_estimated = 1` |
| Districts sharing PBS figures | Lehri and Sibi, with density calculated over their combined map area of 8,262.5 km² |
| Province-wide individually owned tubewells | 91.9% |
| `pct_individually_owned` | Filled for 34 districts; empty for Sohbatpur, never zero |
| Lowest and highest district ownership share | Ziarat 45.4%, Kech 99.9% |
| Highest tubewells per 100 km² | Killa Abdullah 595.6, Barkhan 279.7, Pishin 197.9, Shaheed Sikandarabad 182.1, Loralai 171.7 |
| Earlier columns of the script's output, compared with a run before the changes | Exactly identical |
| Stored values against the CSV text | Exactly identical |
| Script run time / full database load | 0.8 seconds / 1.1 seconds |
| Container restarted | All 35 rows still present |
| Raw files in `CHECKSUMS.txt` | 9 of 9 match |
| Tests | 81 passed (52 from earlier parts, 29 new) |
| Fresh download from GitHub, rerun | 81 tests passed; 9 of 9 raw fingerprints match; no files changed by the run; no `.env` or `.venv` |

### Comparison of the CSV files with the PBS PDFs

| PDF | Check | Result |
|---|---|---|
| Table 8.12 | District label and figures on the same row | 30 of 33 automatically; 3 read by eye (Killa Abdullah, Barkhan, Musakhel), whose figures sit on the next line |
| Table 8.11 | Each district's two figures appear next to each other | 33 of 33. The PDF's text layer shifts district labels, so this does not confirm the label itself. Table 8.12 does, because its totals are identical |
| Table 1 (population) | Each figure appears somewhere in the PDF | 34 of 34 for area, population, male, female and 2017 population. The text layer is jumbled, so the row is not confirmed. Male + female + transgender equals the population in all 34 rows, and the provincial total is present |

Sohbatpur has no figure in Tables 8.11 and 8.12, leaving 33 rows to compare.

### Deliberately broken code, to test the tests

| Change made temporarily | Caught by |
|---|---|
| Sohbatpur's missing ownership turned into zero | The script's own check stopped it |
| Table 8.12 added to the tubewell count | 5 tests failed |
| Wrong population stored in the database | The load's check refused to finish |

All three changes were reverted, and the files compared byte-for-byte with their backups.

| Dead-code check | Result |
|---|---|
| 1. `vulture` | Clean on `core/`, `scripts/` and `tests/`; `api/` does not exist yet |
| 2. Imports and leftovers | No unused imports, commented-out code or `TODO`s. `print()` remains only in `prepare_demand_data.py` as the script's result messages, as accepted in Part 0 |
| 3. Unused files | None |
| 4. Unused dependencies | None; no package was added in this part. psycopg is loaded through `DATABASE_URL`, as in Part 2 |
| 5. Duplicated logic | SQL is only in `core/db.py`. Area is still calculated in two places, on purpose; see Decisions |
| 6. Obsolete references | None |
| Removed | Nothing |

## Decisions and why
"Syed" means Syed Adeem Shah chose it directly. "Claude, in approved plan" means Claude proposed it and Syed approved the plan containing it. "Claude, during build" means it was not in the plan, and Syed was told when it was done.

| Decision | Decided by | Reason | Alternative considered |
|---|---|---|---|
| Approve the Part 3 plan | Syed | Required before building | Change the plan |
| Add the ownership column inside `prepare_demand_data.py` | Claude, in approved plan (the plan asked for this approval by name) | CLAUDE.md says demand data is prepared only by this script | A separate step in `core/clean.py`, which would split the preparation in two |
| Read only `pct_individually_owned` from Table 8.12 | Claude, in approved plan | Its tubewells are the same as Table 8.11's, so reading the counts risks double-counting | Read all columns |
| Use the script's sphere area for per-km² figures | Claude, in approved plan | CLAUDE.md says not to re-implement the script's logic. Tested: both areas give the same ranking order for all 35 districts, and a test keeps this true | Use PostGIS's area from `districts.area_km2`, which would tie the script to the database |
| Keep the PDFs as evidence; do not download the Excel files | Claude, in approved plan | They are PBS's own tables, and a download would add new raw files | Download the `.xlsx` files |
| Default file locations from `core/config.py` | Claude, in approved plan | One short command, and paths defined once | Keep four required arguments |
| Include demand in `load_database` | Claude, in approved plan | A rebuild drops every table it defines, so it must restore this one too | A separate load command |
| Stop the load if the demand file is missing or wrong | Claude, during build | Checks names, empty figures, both PBS totals, and that only Sohbatpur is estimated and empty. A wrong file cannot replace good data | Check only that the file exists |
| Write the demand files with Unix line endings, and add `data/processed/*.md -text` | Claude, during build | The files stay identical on every computer, as Parts 1 and 2 do for theirs | Leave Windows line endings |

## Tests
81 tests pass. The 23 in `tests/test_demand.py` run the script into a temporary folder and compare the result with the saved file. Expected values come from the raw files or hand calculation: the population total, the tubewell total, the Surab to Shaheed Sikandarabad match, the Lehri and Sibi block, the Sohbatpur estimate, Table 8.12 ownership and the 91.9% provincial share. A misspelt district stops the script. Seven kinds of wrong demand file stop the load, each with its own message. The 6 new database tests compare stored values with the CSV using Python's `csv` reader, confirm Sohbatpur's ownership is NULL, compare rankings under both area measures, reject an unknown district and a duplicate row, and prove a missing demand file keeps the old data.

## Limitations
- Population (2023) and tubewells (2024) are snapshots used as fixed inputs, not time series.
- PBS counts Lehri inside Sibi, so both districts show the same combined figures. Adding all 35 rows overcounts, giving 149,921 tubewells. Totals must count each PBS district once.
- Sohbatpur's tubewell figure is an estimate, not a PBS figure, and assumes the same tubewell density as Jaffarabad. Jaffarabad itself has only 98 tubewells, so the estimate is small either way.
- Per-km² figures for 8 districts are approximate, because their map and PBS areas differ by more than 20%: Kalat, Kharan, Killa Abdullah, Killa Saifullah, Mastung, Shaheed Sikandarabad, Sherani and Zhob. Two of the five highest tubewell densities (Killa Abdullah and Shaheed Sikandarabad) are in this group. Shaheed Sikandarabad's map area is 3,712 km² and its PBS area 762 km², so its density would be about 887 instead of 182 on the PBS area. Part 4 repeats the evidence test without these districts.
- The map area is measured on a sphere (346,510 km²), while `districts.area_km2` uses PostGIS's ellipsoid (346,003.5 km²). They differ by 0.08% to 0.20% per district. A page showing both would not divide exactly.
- The ownership CSV shows 0 where PBS prints "–" for cooperative-owned tubewells. The percentage does not use that column, so no result is affected. PBS rounding also means an owner split can differ from its district total by 1 tubewell in 9 districts.
- The population PDF check confirms that each figure exists, but not its row, because the PDF's text layer is jumbled.
- The CSV is written before the script's final checks run, so a failed run can leave a wrong file. `build_demand_rows` then refuses that file, so it cannot reach the database.
- The load reads `demand_by_district.csv` and does not rerun the script. Part 7's pipeline joins them.

## Demo script (5 minutes max)
1. Run `.\.venv\Scripts\python.exe -m scripts.prepare_demand_data` and read out its result: 35 districts, the Lehri and Sibi block, Sohbatpur estimated, and the 8 area differences.
2. Open `data/processed/demand_data_notes.md` and show that each decision is written down.
3. Run `docker compose exec db psql -U groundwater -d groundwater -c "SELECT d.name, m.tubewells_total, m.tubewells_per_100_km2, m.pct_individually_owned FROM demand m JOIN districts d USING (district_id) ORDER BY m.tubewells_per_100_km2 DESC LIMIT 5;"` and show the five highest tubewell densities. Say that two of them have uncertain areas.
4. Run `docker compose exec db psql -U groundwater -d groundwater -c "SELECT d.name, m.population_2023, m.tubewells_total, m.tubewells_estimated, m.shares_pbs_figures_with, m.pct_individually_owned FROM demand m JOIN districts d USING (district_id) WHERE d.name IN ('Sohbatpur', 'Lehri', 'Sibi');"` and explain the shared figures and the flagged estimate.
5. Run `.\.venv\Scripts\python.exe -m pytest -q` and show 81 passed.

## Connections
- **Uses from earlier parts:** the raw PBS files and `check_demand_files` from Part 1; the `districts` table, `core/db.py` and the Docker database from Part 2.
- **Provides to later parts:** the `demand` table and `read_demand`, for the Spearman evidence test in Part 4, the extraction-pressure score in Part 6, and the ownership evidence in the dashboard and reports in Parts 10 and 11.

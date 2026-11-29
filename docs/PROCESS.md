# Build process log

One entry per part, newest at the bottom.

## Part 00 — Audit, clean-up, Git safety (2 November 2026)

**Why:** Prepares the project for every proposal objective and deliverable by making the work recoverable, organised and backed up before any calculations are built.

**What was done:**
1. Audited the folder: 13 files, no Git history, no subfolders, no secrets and no 26-district code.
2. Started Git and connected it to the private GitHub repository.
3. Downloaded and inspected the existing "Initial commit" (`740c89a`, one 74-byte `README.md`), then built on top of it.
4. Added `.gitignore` to keep `.env` files and `.venv` out of Git.
5. Installed Python 3.11.9 beside the existing Python 3.13 and created `.venv`.
6. Moved 12 files into the section 6 folders. All 12 SHA-256 fingerprints were identical before and after.
7. Added `requirements.txt` with only the packages in use.
8. Added `.gitattributes` after Git warned it could change line endings in raw data files.
9. Ran the dead-code check and removed three approved items from `scripts/prepare_demand_data.py`.
10. Wrote the Part 0 documents, committed and pushed.

**Commands to reproduce:**
```powershell
git init
git remote add origin https://github.com/AdeemShah634/Groundwater-Sustainability-Monitoring-Forecasting-System-for-Balochistan.git
git fetch origin
git checkout -b main --track origin/main
winget install --id Python.Python.3.11 --exact --source winget --scope user
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m vulture scripts --min-confidence 80
.\.venv\Scripts\python.exe -m pytest -q
```

**Results:**

| Check | Result |
|---|---|
| Files moved with identical fingerprints | 12 of 12 |
| Satellite CSV rows | 9,800 each, using the v2 column names |
| PBS CSV rows | 34 each |
| `vulture` | No findings |
| `pytest` | No tests ran, because no tests exist yet |
| `prepare_demand_data.py` from its new location | Runs and writes 35 districts |
| Output before and after dead-code removal | Byte-for-byte identical |
| Push check | Laptop and GitHub on the same commit (`92a9a69`) |
| Fresh download from GitHub | 21 files; all 9 raw files byte-identical; no `.env` or `.venv` |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Push `data/raw/` to the private repository | About 3 MB in total, largest file 1.35 MB; the database must be rebuildable from it | Keep raw data off GitHub, which would leave a fresh copy unable to run |
| Skip the `streamlit-prototype` branch | No prototype exists in the folder or the Initial commit, and Syed Adeem Shah confirmed there is no copy to keep | Wait for a copy to be supplied |
| Python 3.11 in `.venv` | CLAUDE.md requires 3.11; this keeps 3.13 untouched | Use 3.13 for Part 0 only |
| Build on the existing commit | Keeps GitHub's history, so no force-push is needed | Overwrite GitHub's history |
| Commit email `adeemshah634@gmail.com` | Matches the existing GitHub commit | `adeemshah233@gmail.com` |
| Store the proposal in `docs/` | Section 6 has no set place for it | Leave it in the root folder |
| Add `.gitattributes` for `data/raw/` | CLAUDE.md forbids modifying raw data, and Git could otherwise change line endings when restoring files | Change Git's line-ending setting, which depends on each computer |

**Removed / changed:** All in `scripts/prepare_demand_data.py`, after a checkpoint commit and approval:

| Item | Why it was dead | Evidence |
|---|---|---|
| Repeated `block_area` assignment | Overwritten before anything read it | Read by hand; output unchanged |
| Unreachable `else` in the second `block_area` assignment | `pbs_block` is always present | Column created in the script and never dropped; output unchanged |
| Aliases for `sohbatpur`, `washuk`, `lehri` | Each mapped a name to itself | The lookup returns the same name without them; output unchanged |

No obsolete files were found to delete.

**Problems met and how they were solved:**
- `git fetch` failed with "terminal prompts disabled" because the hidden command window could not show a sign-in. Running it in a visible terminal tab allowed the browser sign-in.
- Git warned that line endings could change in raw data. `.gitattributes` now excludes `data/raw/` from conversion.
- The proposal mentions Mapbox, Flask and NASA POWER, which CLAUDE.md excludes. The approved proposal was left unchanged, and CLAUDE.md records the current decisions.

**Next:** Part 1 — Data foundation (35 districts).

## Part 01 — Data foundation (35 districts) (2 November 2026)

**Why:** Objective 1 and the FYP-I deliverable "cleaned district-wise dataset": one checked table that every later part reads.

**What was done:**
1. Profiled the raw files read-only and confirmed they match CLAUDE.md.
2. Read NASA's GLDAS-2 README for the GRACE gap months. It does not name them, so they were confirmed from a published review.
3. Wrote `core/config.py` with every constant.
4. Wrote `core/clean.py`: fingerprints, structure checks, flags, map checks, PBS checks, the combined table and the report.
5. Wrote `tests/test_clean.py` alongside the code.
6. Created `data/raw/CHECKSUMS.txt`, `data/processed/combined_monthly.csv` and `docs/reports/part-01-data-quality.md`.
7. Ran the dead-code checks, wrote the documents, committed and pushed.

**Commands to reproduce:**
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m core.clean
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| Combined table | 9,800 rows: 35 districts × 280 months |
| Tests | 26 passed |
| Saved values against raw text | Exactly identical for both value columns |
| Raw files in `CHECKSUMS.txt` | 9 of 9 match; `git diff` shows no raw file changed |
| `grace_gap` = 1 | 385 rows: 11 months × 35 districts |
| Flags | 9,765 `ok`, 35 `unverified_completeness` (May 2026), in each flag column |
| Empty or negative values | 0 |
| Boundaries | 35 valid: 32 Polygon, 3 MultiPolygon |
| Population total | 14,894,402 |
| Tubewell total | 147,476, against CLAUDE.md's "about 147,477" |
| Run time | About 0.2 seconds |
| Fresh download from GitHub, rerun | 26 tests passed; 9 of 9 raw fingerprints match; `combined_monthly.csv` identical to the laptop's; no `.env` or `.venv` |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| `grace_gap` = July 2017 to May 2018 | Stated in Humphrey, Rodell and Eicker's review; NASA's README does not name the months | Wait for the supervisor to confirm |
| Flag only May 2026 as `unverified_completeness` | v2 files have no completeness columns, and CLAUDE.md records incomplete months as usually only the newest | Re-export v3 files |
| Continue without `02_extract_earthengine_30plus.js` | Cleaning does not need it; the gap is stated in the report | Wait for the script |
| Stop on structure problems, flag value problems | A wrong structure cannot be trusted; CLAUDE.md forbids silently fixing values | Drop or repair bad rows |
| Never rewrite `CHECKSUMS.txt` automatically | A changed raw file must stop the run | Refresh it on every run |
| Keep large groundwater jumps unflagged | Nothing shows they are errors; they are reported instead | Flag them as outliers |
| Commit `combined_monthly.csv` | It is an FYP-I deliverable and only 0.63 MB | Keep it off GitHub |
| Use `shapely` without GeoPandas for now | Only shape validity is needed; both are in section 4 | Install GeoPandas now |

**Removed / changed:**
- No dead code was found to remove.
- During the build, `float_precision="round_trip"` was removed because pandas has deprecated it. The exact-text test shows values are still identical.
- `.gitattributes` now also protects `data/processed/*.csv`.

**Problems met and how they were solved:**
- NASA's README PDF and the review PDF could not be read by the web tool. They were read with `pypdf`, installed only in a temporary folder and not added to the project.
- Two research papers could not be opened: one showed a robot check and one refused the request. Neither is cited.
- My first exact-values test compared the data with itself through the same loader, so it could not catch a change. It was replaced by a comparison of the original text.
- In a fresh download, rerunning the cleaning made Git report the data quality report as changed. Its content was identical; only line endings differed. `.gitattributes` now also protects `docs/reports/*.md`.

**Next:** Part 2 — PostgreSQL + PostGIS in Docker.

## Part 02 — PostgreSQL + PostGIS in Docker (2 November 2026)

**Why:** The data layer of the proposal's architecture, supporting Objectives 1 and 2. Every later part reads from or writes to this database.

**What was done:**
1. Ran the start checks: Docker running, port 5432 free, 26 tests passing.
2. Asked how to handle the missing GAUL codes. Syed chose to leave `gaul_code` empty with v2 files.
3. Added SQLAlchemy, psycopg and GeoAlchemy2 to `requirements.txt`.
4. Generated a random password into the git-ignored `.env`, and wrote `.env.example` and `docker-compose.yml`.
5. Started the database and confirmed PostgreSQL 17.5 with PostGIS 3.5.2.
6. Wrote `core/db.py`, added row-preparing functions to `core/clean.py`, and wrote tests alongside.
7. Loaded the data, measured six simplification settings, and chose 0.001 degrees.
8. Restarted the container and read the data directly with `psql`, without project code.
9. Ran the dead-code checks, wrote the documents, committed and pushed.

**Commands to reproduce:**
```powershell
Copy-Item .env.example .env   # then replace both CHANGE_ME values with the same long random password
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| Tables | `districts` 35 rows, `groundwater_monthly` 9,800 rows, `rainfall_monthly` 9,800 rows |
| Stored values against the CSV text | Exactly identical |
| Shapes | 35 valid MultiPolygon, EPSG:4326 |
| `grace_gap` = 1 | 385 rows |
| Flags in `groundwater_monthly` | 9,765 `ok`, 35 `unverified_completeness` |
| Total area from PostGIS | 346,003.5 km² |
| Boundaries | 158 KB simplified, 608 KB full; target under 300 KB |
| Largest area change from simplifying | 0.19% |
| Load time | 1.4 seconds |
| Container stopped and restarted | All rows still present |
| Tests | 52 passed |
| Raw files in `CHECKSUMS.txt` | 9 of 9 match |
| Fresh download from GitHub, rerun | 52 tests passed; 9 of 9 raw fingerprints match; no files changed by the run; no `.env` or `.venv` |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Leave `gaul_code` empty with v2 files (Syed's decision) | v2 files have no codes and no calculation needs them | Export v3 files first |
| Create only the 3 tables this part fills | The other 9 belong to later parts | Create all 12 now |
| Read `.env` with plain Python | `python-dotenv` is not in section 4 | Ask to add it |
| Separate test database | Tests rebuild tables and must never touch real data | Test against the real database |
| One transaction with a check before saving | A failed load leaves the old data untouched | Separate steps |
| Add `geom_simplified` | Section 7b asks to store the simplified version once | Simplify on each request |
| Tolerance 0.001 degrees | Measured: 158 KB, 0.19% largest area change, about 10 km² overlap | 0.005 degrees: 60 KB, 1.04%, about 149 km² |

**Removed / changed:**
- No dead code was found to remove.
- `core/clean.py`: the district numbering inside `build_combined` moved into `district_ids()`, so `build_district_rows` can share it. The 26 Part 1 tests still pass.

**Problems met and how they were solved:**
- The first tolerance, 0.005 degrees, was chosen without measuring. It passed every test but caused about 149 km² of overlap between neighbouring districts. Measuring six values led to 0.001 degrees.
- The first run log showed long decimal numbers such as `607.5800781250000000`. The size calculation now returns ordinary numbers.
- PostGIS gives a total area of 346,003.5 km², not the 346,510 km² in CLAUDE.md. The difference is 0.15% and comes from the sphere used by `prepare_demand_data.py` and the ellipsoid used by PostGIS. Both are recorded, and Part 3 must state which it uses.

**Next:** Part 3 — Demand data.

## Part 03 — Demand data (2 November 2026)

**Why:** The demand part of Objective 1. It provides the inputs for the evidence test (Part 4) and the extraction-pressure score of the composite risk index (Part 6, Objective 4).

**What was done:**
1. Ran the start checks: database healthy, 52 tests passing. Ran the demand script into a temporary folder to see its output before changing anything.
2. Compared the PBS CSV files with the PBS PDFs.
3. Gave Syed the plan, and Syed approved it, including the change to `prepare_demand_data.py`.
4. Changed the script to read `pct_individually_owned` from Table 8.12 and take its file locations from `core/config.py`, then ran it.
5. Added `build_demand_rows` to `core/clean.py` and the `demand` table to `core/db.py`, so a rebuild restores it. Wrote tests alongside.
6. Broke the code on purpose in three ways to prove the tests catch mistakes, then restored it.
7. Rebuilt the real database, read it back with `psql`, and restarted the container.
8. Ran the dead-code checks, wrote the documents, committed and pushed.

**Commands to reproduce:**
```powershell
docker compose up -d --wait
.\.venv\Scripts\python.exe -m scripts.prepare_demand_data
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| `demand` rows | 35 |
| Population, each PBS district counted once | 14,894,402, equal to the PBS total |
| Tubewells, each PBS district counted once | 147,476 (PBS prints 147,477); 147,521 with Sohbatpur's estimate of 45 |
| Province-wide individually owned tubewells | 91.9% |
| `pct_individually_owned` | 34 districts filled; Sohbatpur empty, never zero |
| Earlier output columns compared with a run before the changes | Exactly identical |
| Stored values against the CSV text | Exactly identical |
| Container restarted | All rows still present |
| Raw files in `CHECKSUMS.txt` | 9 of 9 match |
| Tests | 81 passed |
| Fresh download from GitHub, rerun | 81 tests passed; 9 of 9 raw fingerprints match; no files changed by the run; no `.env` or `.venv` |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Add the ownership column inside `prepare_demand_data.py` (Syed approved) | CLAUDE.md says demand data is prepared only by this script | A separate step in `core/clean.py` |
| Read only the percentage from Table 8.12 | Its tubewells are the same as Table 8.11's, so counts must never be added | Read all columns |
| Per-km² figures use the script's sphere area | CLAUDE.md says not to re-implement the script. Both areas give the same ranking order for all 35 districts, and a test keeps this true | PostGIS's area |
| Keep the PBS PDFs as evidence | They are PBS's own tables; a download would add raw files | Download the `.xlsx` files |
| Include demand in `load_database` | A rebuild drops every table it defines | A separate load command |

**Removed / changed:**
- No dead code was found to remove.
- `scripts/prepare_demand_data.py`: new ownership column, file locations from `core/config.py`, fixed line endings and a corrected run command. Its earlier output columns did not change.
- `core/db.py`: `load_problems` and `load_database` now also handle demand.
- `.gitattributes`: added `data/processed/*.md -text`.

**Problems met and how they were solved:**
- The first automatic comparison with the PBS PDFs matched few rows. The PDFs' text layers shift or jumble rows, so it could not rely on labels. Table 8.12 was then confirmed by labels (30 automatically, 3 by eye) and Table 8.11 by neighbouring figures (33 of 33). Table 1 could only be confirmed by each figure existing in the PDF, and this limit is recorded.
- An edit helper stopped on its own check because of the backslashes in the script's old run command, and wrote nothing. That block was then edited directly.
- A `sed` command put a real line break inside a line of code, causing a syntax error on the next run. The line was corrected, and the output was compared with the earlier trial.
- A stray command waited for input and hung the dead-code check. It was stopped, and the check was rerun in full.

**Next:** Part 4 — Trends, rainfall deficit & evidence test.

## Part 04 — Trends, rainfall deficit & evidence test (3 November 2026)

**Why:** Objective 4. It provides the depletion rate and rainfall deficit for the composite risk index in Part 6, and the evidence test required by CLAUDE.md section 3.

**What was done:**
1. Ran the start checks: database healthy, 81 tests passing. Read the source of `pymannkendall` to see how it treats the part-year at the end of the record.
2. Ran a read-only trial in a temporary folder. It showed that evidence test 3 gives opposite answers depending on how the rainfall slope is calculated, and that groundwater trends follow a north-south line.
3. Gave Syed the plan and asked which rainfall measure should decide test 3. Syed chose whole-year totals and approved the plan.
4. Added SciPy, pymannkendall and matplotlib, then wrote `core/analysis.py` and `core/plots.py`, with tests alongside.
5. Checked the limits of the data against published sources, and added them to the report.
6. Added the `trends` and `evidence_tests` tables to `core/db.py`, so a rebuild restores them.
7. Rebuilt the real database and read it back with `psql`.
8. Broke a temporary copy of the project in 10 ways to prove the tests catch mistakes.
9. Ran the dead-code checks, wrote the documents, committed and pushed.

**Commands to reproduce:**
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait
.\.venv\Scripts\python.exe -m core.analysis
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| Groundwater, Seasonal Mann-Kendall | 21 significant falls, 4 significant rises, 10 no significant trend |
| Groundwater, corrected test | 10 significant falls, 0 significant rises (9 to 12 and 0 to 1 across the 12 possible starting months) |
| Fastest fall | Sherani, -1.034 mm/year |
| Rainfall, whole-year totals | 0 significant falls, 7 significant rises, 28 no significant trend |
| Rainfall deficit, June 2025 to May 2026 | Driest Panjgur (percentile 32.6); wettest Jhal Magsi and Kachhi (89.1) |
| Test 1, tubewells | rho -0.447, p 0.007, significant; without the 8 districts rho -0.420, p 0.029, significant |
| Test 2, population | rho -0.105, p 0.547, not significant |
| Test 3, whole-year rainfall (decides) | rho +0.550, p < 0.001, significant |
| Test 3, monthly rainfall (for comparison) | rho +0.134, p 0.443, not significant |
| Over-extraction sentence | Not allowed by the rule, because whole-year rainfall also matches |
| Geography check | Groundwater vs latitude rho -0.855; tubewells vs latitude rho +0.501; tubewell link with latitude held fixed rho -0.042, p 0.815 |
| `trends` / `evidence_tests` rows | 105 / 8 |
| Slopes and p-values against plain Python by hand | Match for all 35 districts and all 3 measures |
| Deliberate breaks caught | 10 of 10 |
| Raw files in `CHECKSUMS.txt` | 9 of 9 match |
| Tests | 164 passed |
| Fresh download from GitHub, in a new environment built from `requirements.txt` | 164 tests passed; 9 of 9 raw fingerprints match; `vulture` clean; no files changed by the run; no `.env` or `.venv` |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Whole-year rainfall totals decide test 3 (Syed chose; Claude recommended) | CLAUDE.md did not define "rainfall Sen's slope", and the two ways disagree. The monthly slope barely reflects the wet months, and test 3 needs a fair measure of rainfall. Chosen after seeing both results, so both are reported | The monthly slope, which would have allowed the sentence |
| Add the geography check | It goes beyond CLAUDE.md, but leaving it out would mislead | A suggestion only |
| Keep the Seasonal test as the main result and show the corrected count beside it | CLAUDE.md names the Seasonal test; it is overconfident here | Replace it |
| The wording rule also needs test 1 to be negative | A significant positive result would make the sentence false | The two conditions as written |
| Same June-May window each year for the rainfall deficit | Matches the stress levels' method; windows do not overlap | Rolling totals |
| Do not store the deficit until Part 6 | CLAUDE.md section 10 has no place for it before `risk_index` | A new table |

**Removed / changed:**
- Removed the 8-district list from `tests/test_demand.py`; it now lives only in `core/config.py`. No other dead code was found.
- `core/db.py`: `load_problems`, `load_database` and `database_summary` now also handle the two new tables.
- `CLAUDE.md` section 3: now names whole-year totals as the rainfall measure for test 3. Syed approved adding this after the part was finished.

**Problems met and how they were solved:**
- Test 3 flipped with the rainfall measure, and CLAUDE.md did not define it. Work stopped and Syed was asked.
- A test found a real bug: if the newest month were empty for every district, `twelve_month_totals` quietly dropped that window and treated the year before as the latest. It now removes only the months at the start that cannot fill a year, and an empty newest window stops the run.
- The wording rule returned NumPy's own True/False type, which failed a test. It now returns a plain value.
- District names overlapped on the charts. A small rule now places each name where it covers no other name, point or edge.
- The published review could not be read through the web fetcher, and this computer has no PDF viewer. A PDF reader was installed in the temporary folder only, and the review was read from there.
- Two temporary scripts failed, one on a character the Windows console cannot print and one on a Python 3.11 syntax limit. Both were corrected. Neither is part of the project.
- A shell command to append this entry was rejected for a quoting error before it changed anything. The entry was then added with the editing tool.
- Some new lines were over the project's 120-character limit. They were wrapped, and the tests rerun.

**Next:** Part 5 — Forecasting & validation.

## Part 05 — Forecasting & validation (12 November 2026)

**Why:** Objective 3 (forecast groundwater 1 to 5 years ahead per district) and the FYP-I deliverable "validated ARIMA/Prophet forecasting models". Part 6 needs Prophet's forecast for the stress levels of future months.

**What was done:**
1. Ran the start checks: database healthy, 164 tests passing.
2. Gave Syed the plan and asked how strictly to separate choosing the settings from reporting accuracy. Syed chose the strict split, before any result existed.
3. Installed Prophet 1.5.0 and statsmodels 0.15.0 after a dry run showed pandas and NumPy would not change, and proved both run here.
4. Found that each district's values have a floor, measured it, and decided to report it without changing data or method.
5. Fixed the candidate settings and the choosing rule in `core/config.py`, then wrote `core/forecast.py` and `core/evaluate.py` with tests alongside.
6. Ran trial backtests into a temporary folder, reading only timing and fit health. One ARIMA candidate broke down, so the way ARIMA is fitted was changed on fit health alone.
7. The session ended on a usage limit and Docker Desktop crashed. The stopping point was written to `PROGRESS.md`, and work resumed from it with 3 workers instead of 6.
8. Added the three tables to `core/db.py`, the result-file readers to `core/clean.py`, three charts to `core/plots.py` and the report to `core/evaluate.py`.
9. Made the real run, rebuilt the real database, and ran all tests.
10. Planted 10 mistakes one at a time in a temporary copy of the project to prove the tests catch them.
11. Ran the dead-code checks, wrote the documents, committed and pushed.

**Commands to reproduce:**
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait
.\.venv\Scripts\python.exe -m core.evaluate
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| Tuning cut-offs / reporting cut-offs | 2009-05 to 2012-05 (forecasts end 2017-05) / 2017-05 to 2021-05 (forecasts start 2017-06) |
| Chosen settings | Prophet `changepoint_prior_scale=0.01`; ARIMA `(1,0,0)(0,1,1,12)` |
| Middle district's RMSE, year 1 | Prophet 5.9 mm, ARIMA 5.3 mm, seasonal-naive 7.6 mm |
| Middle district's RMSE, year 5 | Prophet 16.9 mm, ARIMA 15.5 mm, seasonal-naive 16.9 mm |
| Middle district's RMSE, all 60 months | Prophet 15.3 mm, ARIMA 14.5 mm, seasonal-naive 15.4 mm |
| Lowest RMSE over all 60 months | ARIMA in 28 districts, Prophet in 6, seasonal-naive in 1 |
| Prophet's 80% band, real values inside | 85.0% in year 1, falling to 69.3% in year 5 |
| Prophet's band width in the new forecast | 25.3 mm in year 1, 25.6 mm in year 5: it does not widen |
| Values on the floor | 2,454 of 9,800 within 0.5 mm of their district's lowest value |
| Forecast months below the district's lowest value (old rule: more than 0.5 mm under) | New forecast: Prophet 234 of 2,100 (11 districts), ARIMA 7, seasonal-naive 0. Backtest: Prophet 41.2%, ARIMA 1.4%, seasonal-naive 0% |
| `forecasts` / `backtest_results` / `model_accuracy` rows | 6,300 / 56,700 / 1,050 |
| Run time with 3 workers | 190 seconds. Database rebuild 6.6 seconds |
| Second run with nothing changed | Fitting skipped; all 10 output files byte-identical |
| Part 4 report and charts after the chart-code change | Byte-identical |
| Deliberate mistakes caught | 10 of 10 |
| Tests | 252 passed |
| Push to GitHub | Commit `2d45399`: the same id on the laptop and on GitHub |
| Fresh download from GitHub, tests run with the laptop's environment | 252 tests passed; 66 files; no files changed by the run; no `.env` or `.venv` |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Strict split (Syed chose; Claude recommended), decided before any result | Section 12 forbids tuning on data used to report accuracy; only this split shares no month | Tuning cut-offs 2013 to 2016, with four shared years |
| Candidates and the choosing rule fixed before accuracy was seen | No choice can be coloured by results | Tune after looking |
| One setting per model for all districts | Four cut-offs are too few to tune each district | A setting per district |
| Fit ARIMA with statsmodels' `ARIMA` class | With `SARIMAX`, 31 of 350 fits of one candidate broke down or stopped early; with `ARIMA`, none. Decided on fit health, before accuracy was seen | Keep `SARIMAX` and rescue failures |
| Keep and mark fits that do not go the standard way | Dropping them would flatter the model | Drop them |
| Do not clip forecasts at the floor | The method was fixed before the floor was found | Clip, pending the supervisor's view |
| Prophet stays the forecast shown although ARIMA is more accurate | The approved proposal and CLAUDE.md say so; the result is reported plainly | Switch the main model without approval |
| Result files in `data/processed/`, loaded by `python -m core.db` | Fitting takes minutes; a rebuild must take seconds | Refit during the load |
| Fingerprint includes the two forecasting source files | Stored results always match the committed code; a test enforces it | Fingerprint the data only |
| 3 workers | 6 used enough memory to crash Docker Desktop | 6 workers |

**Removed / changed:**
- No dead code was found.
- `core/db.py`: `load_problems` now takes one table of names and rows, `load_database` inserts the tables in a loop, and the index check lists the tables from the schema. The 164 earlier tests pass unchanged.
- `core/clean.py`: `first_day_of_month` was taken out of `split_combined`, so the month conversion exists once.
- `core/plots.py`: `new_chart`, `add_titles` and `label_axes` were taken out of `district_scatter`, so chart styling exists once. Part 4's five charts are byte-identical.
- `pytest.ini`: one known Prophet deprecation message is hidden.

**Problems met and how they were solved:**
- A value rounded to one decimal looked repeated for seven months. Checking it showed the values are not identical but rest on a floor. It is reported, not corrected.
- The first trial run stopped: one ARIMA fit raised a LinAlgError. A census of 1,400 fits found the fault in one candidate only. Refitting from a vague starting state rescued all six.
- A new test then showed that rescue gave a biased forecast (495.6 for a series averaging 500). Fitting with the `ARIMA` class removed the failures and the bias (499.5).
- Prophet and statsmodels printed hundreds of notices. Harmless ones are now silenced by name, and fits that did not go the standard way are counted and reported.
- A quick shell edit added a byte-order mark to `core/forecast.py`. It was removed, and later edits used the editing tool.
- A throwaway script printed a field that had been renamed, which looked like a failed run. The run itself had succeeded.
- The session ended on a usage limit with the test suite not green, and Docker Desktop crashed. `PROGRESS.md` recorded the stopping point, and the worker count was halved.
- `vulture` flagged test fixtures passed as unused arguments. They are now attached with `usefixtures`.

**Next:** Part 6 — Stress levels & composite risk index.

## Part 05, revision — ARIMA becomes the model shown; floor flag (15 November 2026)

**Why:** Part 5 found ARIMA more accurate than Prophet, and found a floor in the data. Syed brought back three decisions on 14 November 2026. This entry records them and the changes they needed. It is still Part 5 (Objective 3); Part 6 was not started.

**Decisions recorded:**

| Decision | Made by | Date |
|---|---|---|
| ARIMA is the forecast shown on the map, graphs and reports, in place of Prophet. Prophet and seasonal-naive stay stored for comparison | Approved by the supervisor, Dr Raja Asif; reported by Syed | Reported 14 November 2026; recorded 15 November 2026 |
| No forecast is capped or changed. A forecast any amount under its district's lowest-ever real value is flagged `below_floor` | Syed | 14 November 2026 |
| Search NASA's documentation for a stated lower limit and report exactly what is found | Syed | 14 November 2026 |

**What was done:**
1. Searched NASA's documentation and reported the findings to Syed before changing anything.
2. Counted, read-only, from the saved results: ARIMA's forecasts under the floor, and which model was most accurate on the choosing cut-offs.
3. Gave Syed the plan with three defaults. Syed approved it.
4. Set `MODEL_SHOWN = "arima"` in `core/config.py`. Every later part reads the model from there.
5. Made ARIMA return its own 80% band, so its coverage could be measured like Prophet's.
6. Added the `below_floor` column to `forecasts`, filled by one rule in `core/evaluate.py` and checked again by the database with its own query.
7. Rebuilt the report around the model shown: the choice and its date, the choosing-window comparison, both bands, the flagged districts, and what NASA's documents say.
8. Updated tests, labels and names that said Prophet where they meant the model shown.
9. Reran the forecasting step, rebuilt the database, ran all tests and the dead-code checks.
10. Updated `CLAUDE.md`, `PROGRESS.md` and the documents, committed and pushed.

**Commands to reproduce:**
```powershell
.\.venv\Scripts\python.exe -m core.evaluate
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| Model shown | ARIMA, setting `(1,0,0)(0,1,1,12)` |
| ARIMA, middle district's RMSE | Year 1: 5.3 mm. Year 2: 15.6. Year 3: 14.8. Year 4: 15.9. Year 5: 15.5. All 60 months: 14.5 mm |
| ARIMA, middle district's MAE | Year 1: 3.7 mm. Year 5: 9.4 mm. All 60 months: 8.1 mm |
| Lowest RMSE over all 60 months, reporting cut-offs | ARIMA in 28 districts, Prophet in 6, seasonal-naive in 1 |
| Lowest RMSE over all 60 months, choosing cut-offs | ARIMA in 28 districts, Prophet in 0, seasonal-naive in 7 |
| Middle district's RMSE, choosing cut-offs | ARIMA 6.38 mm, Prophet 10.07 mm, seasonal-naive 8.92 mm |
| ARIMA's 80% band, real values inside | 88.6%, 82.1%, 82.2%, 78.8%, 80.3% in years 1 to 5: about right, not too narrow |
| Prophet's 80% band, real values inside | 85.0%, 75.3%, 74.7%, 70.2%, 69.3%: too narrow in years 3 to 5 |
| ARIMA's band width in the new forecast | 25.2 mm in year 1, 28.8 mm in year 5 |
| ARIMA forecasts flagged `below_floor` | 19 of 2,100 months, in 8 districts, by 1.62 mm at most (Nushki 6, Chagai 6, Chaman 2, and 1 each in Sohbatpur, Nasirabad, Jhal Magsi, Jaffarabad, Dera Bugti) |
| Prophet / seasonal-naive forecasts flagged | 258 months in 12 districts / none |
| NASA documentation | No lower limit for `GWS_tavg` is stated in any document that could be read |
| Run time with 3 workers | 318 seconds. Database rebuild 12 seconds |
| Tests | 261 passed |
| Second run with nothing changed | Fitting skipped; no file changed |
| Push to GitHub | Commit `9440ddd`: the same id on the laptop and on GitHub |
| Fresh download from GitHub, tests run with the laptop's environment | 261 tests passed; 66 files; `MODEL_SHOWN = MODEL_ARIMA`; no files changed by the run; no `.env` or `.venv` |

**What NASA's documentation says (checked 15 November 2026):**
- README for NASA GLDAS Version 2 data products (revised 13 August 2025): lists `GWS_tavg` as ground water storage in mm (page 20); gives GWS = TWS - root-zone soil moisture - snow water equivalent - canopy interception, and says the model simulates shallow groundwater (page 25). No minimum, valid range or lower limit in its 34 pages.
- NASA LDAS GLDAS FAQ: nothing on the subject.
- NASA ARSET training slides, April 2026: the model behind GLDAS-2.2 was run with the depth to bedrock increased by 3 m; key limitations are no groundwater pumping and no confined aquifers.
- Getirana and others (2020), with NASA authors: the model holds water in the ground only down to the bedrock, and the bedrock depth must be raised above its default so storage can fall far enough in exceptional droughts.
- Earth Engine catalogue: `GWS_tavg` ranges from 77.0 to 3,599.0 mm over the globe, so the level seen here is not a global minimum.
- Not readable: Li and others (2019), which NASA cites for this product (the publisher refuses automated access), and two NASA Earthdata forum threads (not found).
- That a store reaching only to bedrock can be emptied, giving a floor, is the project's inference. NASA does not state it. The links are in `docs/reports/part-05-accuracy.md`.

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Keep all three models' final forecasts in `forecasts`, labelled by model | Syed said not to delete comparison results; CLAUDE.md keys the table by model | Store ARIMA only |
| `below_floor` means any amount under the lowest-ever value | Syed's wording. It flags 19 ARIMA rows | Only more than 0.5 mm under, which flags 7 rows in 2 districts |
| Record the approval as reported on 14 November 2026 | That is the day Syed reported it; the meeting date was not given | Ask for the meeting date |
| Call a band too narrow only when it falls more than 5 points short of 80% | The reported forecasts overlap, so a smaller shortfall is within chance. Chosen after ARIMA's 78.8% in year 4 was seen, and applied to both models alike | Call any shortfall too narrow |
| Say in the report that ARIMA was chosen after the reporting results were seen | The reported accuracy is then that of the winner. The choosing cut-offs agree, but each model was tuned on them | Say nothing |
| The database checks the flags with its own query | A flag that disagrees with the stored data is refused, as stale results are | Trust the file |
| Draw each model's band in its own colour, faintly | The chart now shows ARIMA, whose colour is orange | A separate band colour per model |

**Removed / changed:**
- `PROPHET_INTERVAL_WIDTH` became `FORECAST_INTERVAL_WIDTH`, because both bands use it. `CHART_BAND` was removed, because the band is now drawn in the model's own colour. Nothing else was removed; `vulture` finds nothing.
- `CLAUDE.md`: sections 3, 4, 6, 9 and 10 now name ARIMA as the model shown, record the approval, the strict split and the floor rule, and list the `below_floor`, `lower_mm` and `upper_mm` columns.
- Report tables now put the model shown first.

**Problems met and how they were solved:**
- The page-reading helper returned raw PDF bytes, and this laptop has no PDF renderer. The two saved NASA PDFs were read with a throwaway script using only Python's built-in modules. Nothing was installed.
- The README's fonts use scrambled character codes, so the first extraction gave gibberish. The script was extended to decode each font with its own character map.
- The first wording rule called ARIMA's band too narrow in year 4 for being 1.2 points short. The rule was given a 5-point slack and the step was rerun.
- The work was interrupted twice by the usage limit. Each time `git status`, the run log and the fingerprint showed exactly what was finished, and nothing was redone.

**Next:** Part 6 — Stress levels & composite risk index. It must use `config.MODEL_SHOWN` for forecast months.

## Part 05, audit — ten checks and four record fixes (15 November 2026)

**Why:** Syed asked for an audit of Part 5 only: each check reported as PASS or FAIL with evidence, and nothing changed without approval. It is still Part 5 (Objective 3); Part 6 was not started.

**What was done:**
1. Checked Git, then took fingerprints (SHA-256) of every output file and every database table as a "before" snapshot.
2. Rebuilt everything from `data/raw` twice: cleaning, demand, a full refit with `--force`, and the database. Compared both runs with each other and with the snapshot.
3. Put back the committed `forecast_run.json`, whose time of the run was the only difference, and reloaded the database. Both then matched the snapshot exactly.
4. Recomputed the Part 5 numbers with the database's own SQL, apart from the project's code, and rebuilt the accuracy report from the stored rows.
5. Ran the tests and the dead-code checks, and compared every Part 5 number in the documents with the database.
6. Syed approved four record fixes. They were made and the tests rerun.

**Commands to reproduce:**
```powershell
.\.venv\Scripts\python.exe -m core.clean
.\.venv\Scripts\python.exe -m scripts.prepare_demand_data
.\.venv\Scripts\python.exe -m core.evaluate --force
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Check | Result |
|---|---|
| 1. Git | PASS: laptop and GitHub both at `b48699e`; working tree clean |
| 2. Fresh run, twice | PASS: refits took 170 and 169 seconds. All 12 output files byte-identical to each other and to the commit, except the time of the run in `forecast_run.json`. All 8 tables identical before, after run 1 and after run 2, except `forecasts.run_at` |
| 3. One clean run | PASS: one `run_at` and one `trained_until`; no duplicate keys; `model_accuracy` recomputed by SQL from `backtest_results` matches all 1,050 rows; saved fingerprint equals the current one |
| 4. Completeness | PASS: 35 districts × 60 months for each model; 945 backtest sets (35 × 3 × 9), each of 60 months |
| 5. Strict split | PASS: choosing forecasts cover 2009-06 to 2017-05, reporting forecasts 2017-06 to 2026-05; no shared month |
| 6. Model shown | PASS: `MODEL_SHOWN = MODEL_ARIMA`; the report, its charts and the database check read it |
| 7. `below_floor` | PASS: ARIMA 19 rows in 8 districts, 1.62 mm at most; no flag disagrees with the database's own comparison; no forecast capped |
| 8. Numbers match | FAIL, now fixed: "more accurate than Prophet in 28 of 35 districts". ARIMA has the lowest error of the three models in 28 and is lower than Prophet in 29. All other numbers match |
| 9. Tests and dead code | PASS: 261 passed; nothing found |
| 10. Documents | FAIL, now fixed: `PROGRESS.md` did not record the strict split |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Put back the committed `forecast_run.json` after the reruns | Nothing was to change without approval, and only the time of the run differed | Keep the new time |
| Pin `numpy==2.4.6`, the version that made the stored results | Part 5's files import NumPy directly; CLAUDE.md section 4 lists every package | Leave it to pandas' own requirement |
| Name the rule on the 12 November floor counts instead of replacing them | This file is a history, and the numbers were right for the rule then in use | Replace them with today's counts |

**Removed / changed:**
- `CLAUDE.md` section 3, the comment above `MODEL_SHOWN` in `core/config.py`, and `docs/parts/part-05-forecasting-validation.md`: "more accurate than Prophet in 28 of 35 districts" became "the lowest error of the three models in 28 of 35 districts (lower than Prophet's in 29)". The comment is not part of the fingerprint, so the saved results stay current.
- `PROGRESS.md`: a row records the strict split; the Part 5 row notes this audit.
- `requirements.txt`: `numpy==2.4.6` added. It was already installed, so nothing was reinstalled.
- This file: the 12 November row on forecast months under the lowest value now names its rule. Under today's rule the counts are ARIMA 19 and Prophet 258, and 2.0% and 45.9% in the backtest.
- Nothing was removed.

**Problems met and how they were solved:**
- Every forced rerun writes a new time into `forecast_run.json`, so the working tree was no longer clean. The time was checked to be the only difference, the committed file was put back, and the database was reloaded from it.

**Next:** Part 6 — Stress levels & composite risk index.

## Part 06 — Stress levels & composite risk index (16 November 2026)

**Why:** Objective 2 (a map of groundwater stress levels per district) and Objective 4 (a composite risk index ranking the districts by depletion urgency, with a sensitivity check). FYP-I deliverable: static FYP-I figures.

**What was done:**
1. Ran the start checks: database up, 261 tests passed.
2. A read-only check before planning found that 2,454 of 9,800 real months (25%) lie within 0.5 mm of their district's lowest value, where the fixed percentile formula still gives every level. Syed approved the plan "with floor flag".
3. Added the stress and risk settings to `core/config.py`.
4. Wrote `core/stress.py` (percentile among the same district's same calendar month, stress level, `on_floor` flag) and its tests. `evaluate.floor_facts` now uses the same floor rule.
5. Wrote `core/risk_index.py` (three percent-rank scores, composite, rank, sensitivity check) and its tests. A hand calculation in exact fractions found five groups of exact ties; rounding error split two of them, so composite scores are rounded to 9 decimals before ranking.
6. Added the tables `stress_monthly` and `risk_index` to `core/db.py`, worked out during every rebuild, and their tests.
7. Ran the colour-blindness validator on the fixed stress colours: Severe against Critical failed. Kept the colours and added lines over the two worst levels and a triangle for the floor.
8. Drew four figures with shapely and matplotlib and wrote the two reports from the code. Found that forecast stress is almost all Stable, checked why, and reported it.
9. Refitted the forecasts once (the fingerprint includes `evaluate.py`), rebuilt the database, ran all tests and the dead-code checks.
10. Updated `CLAUDE.md`, `PROGRESS.md` and the documents, committed and pushed.

**Commands to reproduce:**
```powershell
.\.venv\Scripts\python.exe -m core.evaluate
.\.venv\Scripts\python.exe -m core.stress
.\.venv\Scripts\python.exe -m core.risk_index
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| `stress_monthly` | 11,900 rows: 9,800 real + 2,100 ARIMA forecast; 2,498 flagged `on_floor` (2,454 real, 44 forecast) |
| May 2026 | 0 Severe, 2 Critical (Chagai, Nushki), 2 Moderate (Chaman, Killa Abdullah), 31 Stable |
| On the floor, May 2026 | 5 districts; 4 of them Stable (Jaffarabad, Jhal Magsi, Nasirabad, Sohbatpur) |
| Real months on the floor | 2,454 (25.0%), all 35 districts: 727 Severe, 837 Critical, 355 Moderate, 535 Stable |
| Share of months per level over the record | The same in every district: 8.6% Severe, 12.9% Critical, 8.6% Moderate, 70.0% Stable |
| Forecast stress | Year 1: 93.8% Stable, 5.0% Severe (the 19 months under the floor and 2 more). Years 2–5: 99.8% Stable. Middle forecast at percentile 65–67 |
| Forecast band crosses a level | 93.6% of months in year 1, 97.9–98.1% in years 2–5 |
| `risk_index` | 35 rows as of May 2026. Rank 1: Barkhan and Killa Abdullah (77.9); 3 Pishin (76.5); 4 Chaman (70.1); last: Jhal Magsi (21.6) |
| Ties | Five groups (ranks 1, 7, 10, 12, 21); the group ranked 10 or better holds 11 districts |
| Sensitivity check | Of the 11: 7 stay with depletion doubled, 9 with rainfall deficit doubled, 8 with extraction doubled; largest move 12 places |
| Colour check | Severe against Critical: colour-blind separation 4.2 (8 wanted), normal 14.9 (15 floor); Critical against Stable 6.5 (borderline); yellow 1.55:1 on white |
| Refit | 163 seconds; the three result files, the Part 5 report and charts byte-identical; `forecast_run.json` changed in 2 lines (fingerprint, run time) |
| Run times | `core.stress` 5.5 s, `core.risk_index` 1.5 s, `core.db` 6.8 s; importing `core.db` 2.1 s, without Prophet |
| Tests | 317 passed |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Stress formula unchanged; months on the floor flagged `on_floor` (Syed, 16 November 2026) | Flag, never change, as for `below_floor` | Round values before ranking |
| Percent rank (rank − 1) / 34 × 100, ties averaged; extraction not ranked again (approved with the plan) | Worst 100, best 0; the ranking is the same with other common formulas (tested) | `percentileofscore(kind="mean")` |
| Composite rounded to 9 decimals; ties share the better rank | Rounding error split exact ties, one on the top-10 boundary | Exact fractions |
| Stress and risk rows worked out during `python -m core.db` | Fast; a rebuild must restore every table | Separate result files |
| Fixed colours kept; lines and a triangle added on the maps | Colours are a settled decision; the maps must not rely on colour alone | Change the colours |
| Horizon-year rule imported from `evaluate.py` only inside the stress report | Avoids copying it and keeps Prophet out of the database rebuild | Copy the one-line rule |
| Forecast stress reported as it is, with its band check | Honesty rule: the all-green forecast maps say more about the model than the future | Leave the forecast maps out |

**Removed / changed:**
- `core/evaluate.py`: `floor_facts` calls `stress.lowest_values` and `stress.on_floor` instead of its own copy of the floor rule. This changed the fingerprint, so the forecasts were refitted once; the results are byte-identical.
- `tests/test_db.py`: two failed-load tests now leave out the oldest row instead of the newest, because the risk index needs the newest 12 months of rainfall and would stop the load before the database's row check.
- `CLAUDE.md`: section 3 records the floor flag, forecast months against the real record only, the colour check, the percent-rank formula, ties and rounding; section 10 adds `on_floor`.
- `PROGRESS.md`: two open items closed (rainfall deficit stored; later tables rebuilt), four updated or added.
- Nothing was removed; `vulture` finds nothing.

**Problems met and how they were solved:**
- The first risk tests assumed no ties. The real data has five tie groups, and the computer's last digit split two (Duki 60.784313725490200, Kharan 60.784313725490193; Mastung and Washuk at rank 10). Fixed by rounding before ranking; a test with 0.1 + 0.2 + 0.3 shows the problem.
- An older database test stopped earlier than intended once the risk index needed the rainfall deficit. The test input was changed so it again reaches the database's own check.
- The first maps put the legend over the source line or the title, and a legend attached to one map shrank the others. Fixed by placing the single map's legend inside its empty north-west corner and giving the small maps a header strip of their own.

**Next:** Part 7 — One-command pipeline & updates.

## Part 07 — One-command pipeline & updates (20 November 2026)

**Why:** Objective 2 (the map is "updated as new satellite data becomes available") and the rule that the database can always be rebuilt from `data/raw/` with one command. FYP-I deliverable: a reproducible, tested system ready for the FYP-II dashboard.

**What was done:**
1. Ran the start checks: database up, 317 tests passed. Syed approved the plan with "ok, check only": the live Earth Engine test only checks; the project stays on the verified v2 data.
2. `core/config.py` picks the satellite files in use: the newest saved update in `data/raw/satellite_updates/<month>/`, or the v2 files while there is none. `LAST_MONTH` follows it. Added `env_setting` (one reader for `.env`) and the Part 7 settings.
3. `core/clean.py`: the main fingerprints leave out saved updates (each has its own `CHECKSUMS.txt`, which must exist); `check_usable` stops on any `incomplete`, `missing` or `invalid` value; the data quality report names the files used and explains completeness for each extraction version.
4. `core/db.py`: the run log `pipeline_runs` in its own table group, so a rebuild keeps it; a successful load writes its run in the same transaction; `check_connection`; a 5-second limit on every connection attempt (step 9).
5. Wrote `scripts/run_pipeline.py` (7 steps in order, each timed; `--fresh` refits the forecasts; a failed step is recorded as a failed run) and its tests.
6. Installed `earthengine-api` 1.7.53 (listed in CLAUDE.md section 4) and pinned it; added `EE_PROJECT` to `.env.example`.
7. Wrote `scripts/update_satellite_data.py` (newest whole month; a complete new extraction, a year per request; the cleaning step's checks; comparison with the files in use; saved in its own folder with fingerprints written last; `--check` saves nothing) and its tests, with a stand-in for Earth Engine.
8. Ran `run_pipeline --fresh` and a normal run; every output is byte-identical except the forecast run's time and the report lines changed on purpose.
9. The connection test hung: on Windows the database library never notices a refused connection without a time limit. Every connection now gives up after 5 seconds.
10. Measured the forecasting step inside the pipeline (245 s) against alone (172.6 s); repeated on a quiet laptop: 171.5 s. No change needed.
11. Syed signed in to Earth Engine and gave the project ID (kept in `.env` only). The live `--check` found whole months to 2026-08 and values that differ from v2. Scratch tests (outside the project) found the cause: v2 averaged at 27,830 m (groundwater) and 5,566 m (rainfall), the datasets' own pixel sizes, while the v3 script used 5,000 m. Syed decided updates match v2. The rerun reproduced all 9,800 shared values of each measure exactly.
12. Corrected CLAUDE.md (it said "computed at 5 km"), aligned `earthengine/extract_balochistan_gee.js`, added a test that keeps the two scripts' settings equal, ran all tests and the dead-code checks, wrote the documents, committed and pushed.

**Commands to reproduce:**
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\earthengine.exe authenticate --auth_mode localhost   # once per computer; the person signs in
.\.venv\Scripts\python.exe -m scripts.run_pipeline --fresh
.\.venv\Scripts\python.exe -m scripts.run_pipeline
.\.venv\Scripts\python.exe -m scripts.update_satellite_data --check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m vulture core scripts tests --min-confidence 80
```

**Results:**

| Item | Result |
|---|---|
| `run_pipeline --fresh` | 191.5 s on a quiet laptop: clean 0.2 s, demand 1.4 s, trends 3.4 s, forecasts 171.5 s, stress 6.9 s, risk 2.2 s, database 5.8 s. The first fresh run took 271.3 s (forecasts 245.0 s), straight after the install |
| Normal run (forecasts unchanged) | 29.0 s, then 15.6 s; step 4 "saved results kept" |
| Outputs of a fresh run | Byte-identical: combined data, demand file, forecasts, backtest, accuracy, all reports and figures. Changed: `forecast_run.json` (run time only) and two lines of the data quality report, on purpose |
| Run log | 4 runs recorded in the real database, all `success`, data to 2026-05 |
| Earth Engine | Newest daily groundwater image 2026-08-31, newest rainfall pentad 2026-09-26: whole months to 2026-08, 3 newer than v2 |
| First check (5,000 m, the v3 script's setting) | Shapes identical. Groundwater: 8,536 of 9,800 values differ by more than 0.01 mm (median 0.31, largest 4.29 mm, Nushki 2020-07; 99% a steady shift per district). Rainfall: 7,099 differ (median 0.03, largest 3.55 mm, Barkhan 2016-03) |
| Effect of that difference (scratch test) | Groundwater slopes change by at most 0.03 mm/year (2 of 35 labels flip); whole-year rainfall slopes by at most 0.13 mm/year (no label flips); risk ranks agree at rho 0.997, largest move 4 places; Washuk leaves the shared 10th place |
| Cause | 14 samples (7 districts, 2005-2026): 27,830 m and 5,566 m reproduce v2 to 6 decimal places. The exact native grids and the nominal scales (27,829.87 m, 5,565.97 m) miss by up to 0.15 mm |
| Second check (v2 sizes) | 9,800 shared values of each measure, largest difference 0.000000 mm, 0 over 0.01 mm; 105 new rows; shapes identical; 90.1 s |
| Tests | 359 passed (42 new) |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| An update saves a complete new extraction in its own folder with its own fingerprints; the newest saved one is used | `data/raw/` never changes and extractions are never mixed; old and new can be compared | Add only the new months on top of the v2 files |
| Check only (Syed) | A saved update changes every result; the project stays on the verified v2 data | Save the 3 new months now |
| Updates use 27,830 m and 5,566 m (Syed) | Reproduces v2 exactly, so an update only adds months | Keep 5,000 m (shifts the history slightly) |
| Whole months only; the pipeline stops on `incomplete`, `missing` or `invalid` (closes the Part 4 open item) | A part-month of rain would look like a drought; flag and stop, never use or drop silently | Drop incomplete newest months automatically |
| `pipeline_runs` kept across rebuilds; a successful run written in the load's transaction | The log cannot be rebuilt from the raw files and must never claim data the tables do not hold | Write it separately; drop it with every rebuild |
| Database checked before any step; 5-second connection limit | Fail in seconds, not after the forecasts; the Windows hang | No check |
| Demand script run unchanged in its own process | CLAUDE.md forbids re-implementing it; its exit and messages stay as tested | Call it inside the pipeline's process |
| The satellite files are chosen in `config.py` at start-up; an update starts the pipeline as a new process | Every existing default follows the files in use without changing other modules | Pass the paths through every function |
| One `.env` reader, `config.env_setting` | `DATABASE_URL` and `EE_PROJECT` read the same way | A second copy of the reader |

**Removed / changed:**
- `core/db.py`: `read_database_url` now uses `config.env_setting`; its own `.env` reading and the `os` and `Path` imports were removed.
- `core/clean.py`: the v2 limitation line on the missing script now states the Part 7 reproduction instead of "cannot be checked".
- `earthengine/extract_balochistan_gee.js`: `SCALE = 5000` replaced by `GW_SCALE = 27830` and `RAIN_SCALE = 5566`.
- `CLAUDE.md`: the method description corrected (it said "computed at 5 km"); Updates records how updates are stored, whole months, check only and the v2 sizes; rule 6 and section 10 note that `pipeline_runs` is kept.
- `requirements.txt`: `earthengine-api==1.7.53`. `.env.example`: `EE_PROJECT=`.
- Nothing was deleted; `vulture` finds nothing.

**Problems met and how they were solved:**
- The test of an unreachable database hung. The database library on Windows waits for ever on a refused connection; a 5-second limit on every connection fixed it (a plain socket is refused in 2.1 s).
- The first fresh run's forecasting took 245 s against 172.6 s alone. Rerun on a quiet laptop: 171.5 s, so the pipeline adds nothing; the slow run followed the install of `earthengine-api`'s many files.
- Google refused to list Syed's Cloud projects through the Earth Engine sign-in (the API is not switched on for Google's sign-in tool). Syed read the project ID from the Cloud website instead.
- A few Earth Engine requests were answered "too many at once" (429); the library retried them by itself.
- The live check differed from v2. Measured before deciding: size, pattern, effect on results, then the cause, found exactly. Syed chose to match v2; the rerun matched exactly.

**Next:** Part 8 — FastAPI service.

## FYP-I version — what was added after Part 7 (27 November 2026)

**Why:** The proposal's FYP-I deliverables (the dataset; validated ARIMA/Prophet models; proposal and dataset
discovery) are shown in their own version, with a React dashboard as the FYP coordinator asked. This repository
starts with the real history up to Part 7 (20 November 2026, unchanged); everything after it was added on
27 November 2026, taken from the project's later development steps with every FYP-II part left out.

**What was done:**
1. The history up to Part 7 was copied commit for commit (21 commits, the same dates and fingerprints), with one
   branch, `main`, and no link to any other repository.
2. Added from the later steps, as they are today:
   - the satellite data update to September 2026 with GAUL codes (step A4): `data/raw/satellite_updates/2026-09/`,
     `earthengine/extract_balochistan_gee_v3_latest.js`, `docs/reports/data-v3-update.md`; the old
     `extract_balochistan_gee.js` was removed, as A4 had done with the project owner's ok;
   - ARIMA and Prophet with two yardsticks, seasonal-naive and the normal year (steps A6 and S2), the strict-split
     backtest, and the reliable horizon H (step S3) with its own report, `docs/reports/reliable-horizon.md`;
   - the read-only API for the four pages (steps A1 and F2), on port 8001;
   - the four pages (steps F1 and F2): Overview, Dataset Explorer, Model Comparison & Validation, About;
   - their tests, and `scripts/start_demo.py`, which the browser tests use to build and start the website.
3. Left out, as FYP-II scope: every page, address, setting, style and test of the interactive map, the risk
   ranking and the long-term outlook, including `core/outlook.py`, the outlook's simulated paths in
   `core/forecast.py` and the map library Leaflet. `/api/trends` was left out too: no page needs it (the Dataset
   Explorer's trend comes from `/api/dataset`). The stress levels and the risk index of Part 6 stay in the pipeline
   and in their reports, as they were at Part 7, without a page or an address.
4. Own settings: database container `gw-fyp1-db` (project `gw-fyp1`, port 5433, volume `gw-fyp1_db_data`), API
   port 8001, website ports 5174 and 4174, its own `.env` with a new password, its own Python environment and
   website libraries at the same versions.
5. New guard test `tests/test_fyp1_scope.py`: it fails if an FYP-II address, field, page, component, library or
   setting comes back.
6. New `CLAUDE.md` (FYP-I scope only), `PROGRESS.md` and `README.md`.

**Commands to reproduce:**
- `docker compose up -d --wait`
- `.\.venv\Scripts\python.exe -m scripts.run_pipeline --fresh`
- `.\.venv\Scripts\python.exe -m pytest`

**Results:**
- The pipeline rebuilt everything from `data/raw/` in 3.2 minutes: 9,940 rows (Feb 2003 – Sep 2026), every model
  refitted (168 s), H = 0 months, 8,400 forecast rows, 12,040 stress rows, 35 risk rows.
- Same numbers as the development version, checked value by value: the cleaned data, the demand table, all 75,600
  backtest rows, 8,400 forecast rows and 1,400 accuracy rows are identical; so are the API answers both versions
  share (districts, shapes, model accuracy, dataset, both CSV downloads byte for byte, 35 monthly records, 140
  forecasts, 140 past-forecast records). The only difference on screen: the floor note no longer mentions stress
  levels, which no FYP-I page shows.
- Tests: 443 passed in 3.5 minutes, on the FYP-I database (port 5433). Dead-code check: clean (one leftover import removed). No personal names outside this logbook.

**Decisions:**
| Decision | Reason | Alternative considered |
|---|---|---|
| Take today's code and remove the FYP-II parts, instead of Part 7's code with additions | The shared code then stays the same, so the numbers are the same by construction, and the personal names removed in step A6 stay removed | Part 7's files plus the additions: older texts with names, and a mix of versions |
| Remove the long-term outlook's simulated paths from `core/forecast.py` | They belong to the FYP-II outlook. The code fingerprint changed, so every model was refitted: the refit reproduced every number exactly | Keep `forecast.py` word for word and reuse the saved results, leaving FYP-II code in |
| Own ports for the API (8001) and the website (4174) | The two versions can run side by side without mixing; it also made the comparison above possible | Share 8000 and 4173 and rely on stopping one version first |
| Keep `scripts/start_demo.py` | The browser tests use it; step F4 wraps it in `start_fyp1.bat` | Copy its functions into the tests |
| The reliable-horizon report keeps only H | Its second section was the long-term outlook (FYP-II); H's figures and rule are unchanged | Keep the old report name and both sections |

**Removed / changed:** `earthengine/extract_balochistan_gee.js` (removed in step A4 with the project owner's ok);
`README.md`, `CLAUDE.md`, `PROGRESS.md` rewritten for the FYP-I version; `docker-compose.yml` and `.env.example` now
use port 5433 and the project name `gw-fyp1`.

**Problems met and how they were solved:**
- The browser tests start the website through `scripts/start_demo.py`, first left out as a demo file; it was
  brought in, and its double-click file is left to step F4.
- `core/forecast.py` held the outlook's simulations, so the saved results could not simply be reused; the models
  were refitted and compared, and nothing changed.

**Pushed:** to the private GitHub repository after the project owner confirmed its address: `main` only,
26 commits (the 21 up to Part 7 and the 5 above), no tags.

**Next:** F4 — Docker and demo scripts (`start_fyp1.bat`, `stop_fyp1.bat`, `docs/demo-guide.md`, cold-start test,
tag `fyp1-release`).

## F4 — Start and stop files, demo guide, cold-start test (28 November 2026)

**Why:** The FYP-I demonstration must start and stop with a double-click, never meet the development version, and
come with a script of what to show and say.

**What was done:**
1. `start_fyp1.bat`: from its own folder, runs `scripts/start_demo.py`: starts the database container and waits
   until it is ready, builds the database if it lacks the newest results, builds the website, starts the API (8001)
   and the website (4174), opens the browser. A missing Python setup is explained in the window.
2. `stop_fyp1.bat`: runs `scripts/start_demo.py --stop` (new): stops whatever Python or Node program listens on the
   API's and the website's ports (from `core/config.py`), wherever it was started, then `docker compose down`, which
   removes the container and keeps the data volume `gw-fyp1_db_data`.
3. `docs/demo-guide.md`: the demo-day checklist, a 15-minute script (what to click, what to say, with the figures on
   the screens), 20 likely questions with short answers, what the two files do, what to do if something goes wrong;
   10 screenshots in `docs/figures/demo/`.
4. Tests: `--stop`'s parts (which processes it finds, which it ends, that the data volume stays) and the two files
   and the database settings (`tests/test_start_demo.py`).
5. Cold-start test with the development version: its stop file, then `start_fyp1.bat`; later `stop_fyp1.bat`, then
   its start file.

**Commands to reproduce:** double-click `start_fyp1.bat` and `stop_fyp1.bat`, or
`.\.venv\Scripts\python.exe -m scripts.start_demo` and `... --stop`; `.\.venv\Scripts\python.exe -m pytest`.

**Results:**
- Cold-start test passed: after the development version's stop file, `start_fyp1.bat` had the dashboard answering in about 7 seconds (its database already built) with only `gw-fyp1-db` in Docker; `stop_fyp1.bat` stopped the API and the website and removed the container, keeping the volume; the development version then started again from its own kept data.
- 450 tests pass (7 new), run with the dashboard started by `start_fyp1.bat`; vulture clean.

**Decisions:**
| Decision | Reason | Alternative considered |
|---|---|---|
| Stopping in Python (`start_demo.py --stop`), the ports read from `core/config.py` | Every constant is defined once; the parts can be tested | A PowerShell line in the stop file with the port numbers typed again |
| Only Python and Node programs on the two ports are stopped | Nothing else that happens to use a port is ever ended | Stop any program on those ports |
| `docker compose down` without `-v` | The container goes, the data stay, so the next start takes seconds | `docker compose stop`, which leaves the container behind |
| The tag `fyp1-release` after the project owner's own test | The tag then marks the version actually checked | Tag before the test, as the split plan lists |

**Removed / changed:** `README.md` and `CLAUDE.md` name the two files and the guide.

**Problems met and how they were solved:** none.

**Tested:** by the project owner from a cold start on 28 November 2026 ("It works"). This commit is tagged
`fyp1-release` and pushed with the tag.

**Next:** nothing planned. From the tag on, this folder only gets fixes the project owner asks for.

## Fix — Past forecasts taken off the Model comparison page (29 November 2026)

**Why:** The project owner asked for a shorter Model comparison page for the FYP-I presentation on 30 November 2026.
The page keeps every result of the deliverable "validated ARIMA/Prophet forecasting models": the summary, the test,
the method tables, the two charts by forecast year and ARIMA's 5-year forecast. The same page in the complete project
was changed in the same way.

**What was done:**
1. `web/src/pages/ModelsPage.jsx`: the "Past forecasts against what really happened" section removed: its heading,
   the May 2017 / May 2019 / May 2021 buttons, the chart and its two caption lines. The page's one district list was
   in that section; it moved into the card "ARIMA's forecast for the next 5 years", under its heading.
2. Removed because only that section used them (deletion table approved by the project owner): `PastForecastsChart`,
   `OTHER_MODEL_DASH` and the `useState` import (`web/src/components/Charts.jsx`), `TRACK_RECORD_CONTEXT_MONTHS`
   (`web/src/settings.js`), the `.tabs-small` rules (`web/src/styles.css`), the address
   `GET /api/districts/{id}/track-record` and "past forecasts" in the API's description (`api/main.py`),
   `PastForecast` and `TrackRecord` (`api/schemas.py`), `TRACK_RECORD_ORIGINS` (`core/config.py`),
   `read_district_backtest` (`core/db.py`), `track_record` and `number_or_none` (`core/model_choice.py`).
3. Tests: the two track-record API tests and the browser test of the cut-off buttons removed; the address taken out of
   the address lists in `tests/test_api.py` and `tests/test_fyp1_scope.py`. New browser test: the page's one district
   list is in the forecast card and changes its district, and the past forecasts are gone.
4. `docs/demo-guide.md`: the May 2017 / 2019 / 2021 step and its screenshot removed; the 5-year forecast step now uses
   the district list in its card. `docs/figures/demo/demo-09-five-year-forecast.png` retaken with the list;
   `demo-08-past-forecasts.png` deleted.

**Commands to reproduce:** `.\.venv\Scripts\python.exe -m pytest`;
`.\.venv\Scripts\python.exe -m vulture core api scripts tests --min-confidence 80`;
`.\.venv\Scripts\python.exe -m scripts.run_pipeline`.

**Results:** 448 tests pass (450 before: 3 removed, 1 added); vulture clean; the pipeline ran in 16 seconds without
a refit and changed no saved file. After a restart of the dashboard, the Model comparison page loaded with no console
errors; its six API requests answered 200, none asked for the removed address (which now answers 404), and the
district list changed the forecast card's district.

**Decisions:**
| Decision | Reason | Alternative considered |
|---|---|---|
| The district list moved into the ARIMA forecast card | It was the page's only district list, and the forecast chart follows it | Remove it with the section: the forecast's district could then not be changed on this page |
| `TRACK_RECORD_YEAR_TICK_STEP` kept under its name | The 5-year forecast chart still uses it | Rename it, a change nobody asked for |
| The backtest and the A6 record in `docs/reports/forecast-review.md` kept | The page's tables and charts use the backtest; the report is the history of step A6 | — |
| The tag `fyp1-release` left on the tested release | It marks the version the project owner tested on 28 November 2026 | Move it to this commit |

**Removed / changed:** the items in steps 1–4. Evidence that they were unused: `git grep` found no other use, and
vulture is clean.

**Problems met and how they were solved:** none.

**Next:** nothing planned; this folder only gets fixes the project owner asks for.

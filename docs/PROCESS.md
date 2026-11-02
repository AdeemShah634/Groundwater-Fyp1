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

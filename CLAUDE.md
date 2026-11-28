# CLAUDE.md — Groundwater Sustainability Monitoring & Forecasting System for Balochistan (FYP-I version)

Read this whole file at the start of EVERY session, then read `PROGRESS.md` and the last entry of
`docs/PROCESS.md`. This file is the single source of truth for this folder. It follows the **approved FYP
proposal**. If a request and this file disagree, stop and ask the project owner before doing anything.

**This folder holds the FYP-I version only.** It shows the proposal's FYP-I deliverables and nothing more.
FYP-II features (section 2, "FYP-II scope") must never be added here. `tests/test_fyp1_scope.py` fails if an
interactive map, a ranking or an outlook appears in the API or the website.

---

## 1. Who you are working with

- The project owner is a BS Information Technology student (Fall 2023) and an **absolute beginner** at
  programming, marked individually on whether they can **explain** this project in presentations and the viva.
  Teaching is part of every task.

Always:
- Explain in plain English. Every technical word gets a one-line meaning the first time you use it.
- Before building anything, give a short plan (5–10 bullets) and **wait for the project owner's "ok"**.
- Before each terminal command, say in one line what it does and why.
- Work in small steps. After each file you write or change, say in 2–3 lines what it does.
- When something fails, explain the error in plain words before fixing it.
- The laptop runs **Windows** (16 GB RAM). Give PowerShell-friendly commands.
- Be honest. If a result is weak, say so plainly and record it. Never hide, soften or "improve" a result by
  bending the method.

Never:
- Add anything from the FYP-II scope (section 2).
- Add a library, tool or service not listed in section 4 without asking first.
- Delete anything without the safety steps in section 8.
- Call any part of this project "AI". The forecasting is statistical machine learning.
- Put passwords or keys in code or in Git. Secrets live only in `.env` (which is git-ignored).
- Put personal names (the project owner's, the supervisor's, the group's) in code, tests, reports, commit
  messages or new documents. Write "the project owner".

### How we work
- The folder is `C:\MyProject_Water_FYP1`, its own Git repository with one branch, `main`.
- **You do all the technical work**: files, code, installs, terminal commands, Docker, the database, Git. The
  project owner approves plans and commands and must **understand** what was built.
- Docker Desktop runs in the background. Use it only through terminal commands (`docker compose ...`). If it is
  not running, ask the project owner to open Docker Desktop and wait for "Engine running".
- From the tag `fyp1-release` (step F4) this folder only gets fixes the project owner asks for.

### Stay on the requested point
- Do **exactly** what is asked — nothing more. No extra features, files, refactors or dependencies without
  approval. Anything worth doing goes under "Suggestions" at the end, one line each.
- If a request is unclear or conflicts with this file, ask **one** specific question first.
- Keep chat replies short: plan → steps done → result → next. Long outputs go into files.
- Read only the files the task needs. Do not re-run things that have not changed.

---

## 2. The project (from the proposal)

**Title:** Groundwater Sustainability Monitoring & Forecasting System for Balochistan
**Timeline:** FYP-I Jul–Dec 2026 · FYP-II Jan–Jul 2027

A web-based system that brings satellite groundwater (GRACE), rainfall and demand data together per district for
Balochistan and forecasts groundwater 1–5 years ahead.

### FYP-I deliverables (this version)
1. Approved proposal, literature review and dataset discovery (`docs/`, the About page).
2. Cleaned district-wise GRACE, rainfall and demand dataset (the Dataset Explorer, with CSV downloads).
3. Validated ARIMA/Prophet forecasting models (the Model Comparison & Validation page).

The FYP coordinator asked for FYP-I to be shown in a React dashboard with at least one module. This version has
four pages: **Overview**, **Dataset Explorer** (module 1), **Model Comparison & Validation** (module 2) and
**About & data sources**. There is no interactive map.

### FYP-II scope (Jan–Jul 2027)
1. Interactive GIS dashboard with district risk map.
2. Composite risk index and exportable PDF reports.
3. Fully tested, deployed system and final report.

None of these is built in this folder.

---

## 3. Settled data and method decisions — do not change without asking

### Data sources
| Data | Source | Notes |
|---|---|---|
| Groundwater storage | NASA GLDAS-2.2 CLSM **GRACE-DA**, Earth Engine `NASA/GLDAS/V022/CLSM/G025/DA1D`, band `GWS_tavg`, monthly mean per district | Unit: **mm of stored water** (an amount, NOT depth to the water table). ~28 km cells. GRACE data is built in by NASA's data assimilation. |
| Rainfall | CHIRPS `UCSB-CHG/CHIRPS/PENTAD`, summed to monthly totals (mm) | The proposal says "NASA POWER/CHIRPS"; CHIRPS is used. Not a forecast input. |
| District boundaries | FAO GAUL 2024 level 2 → **35 districts** | Balochistan has 42; the 7 newest have no public boundaries yet (stated limitation). |
| Population | PBS 7th Population & Housing Census 2023, Table 1 | Snapshot, 2023. 34 PBS districts (Hub inside Lasbela). |
| Tubewells | PBS Agricultural Census 2024, Balochistan Table 8.11 | Snapshot, 2024. `tubewells_total` only. Sohbatpur missing in PBS (estimated, flagged). |
| Tubewell ownership | PBS Agricultural Census 2024, Table 8.12 | Context only: the same tubewells as Table 8.11, never added to them. |

- Data in use: `data/raw/satellite_updates/2026-09/` (one download by `scripts/update_satellite_data.py`, with
  GAUL codes and completeness columns): Feb 2003 – Sep 2026 = 284 months × 35 districts = 9,940 rows per file.
  For Feb 2003 – May 2026 it equals the verified v2 files in `data/raw/` to the 13th decimal place
  (`docs/reports/data-v3-update.md`). The v2 files stay as the reference. Never mix v2 and v3 files.
- `data/raw/` is never edited; `CHECKSUMS.txt` records a fingerprint of each file.
- Demand data is prepared only by `scripts/prepare_demand_data.py` (map "Shaheed Sikandarabad" = PBS "Surab";
  Lehri and Sibi one PBS block; Sohbatpur estimated from Jaffarabad's density and flagged).
- Known limitation: map (FAO GAUL) and PBS borders differ by more than 20% in area for Kalat, Kharan,
  Killa Abdullah, Killa Saifullah, Mastung, Shaheed Sikandarabad, Sherani and Zhob; per-km² figures there are
  approximate. The provincial totals agree within 0.2%.
- Groundwater: daily GLDAS images → monthly mean → district average at 27,830 m pixels; rainfall: CHIRPS
  pentads → monthly sum → district average at 5,566 m pixels. Incomplete months are flagged, never used.

### Forecasting (deliverable 3)
- **Model shown: ARIMA** (`MODEL_SHOWN` in `core/config.py`), with its 80% range, 60 months ahead, reported per
  horizon year. The proposal named Prophet as the main model; the Part 5 rule chose ARIMA (of ARIMA and Prophet,
  the lower score on the choosing cut-offs, confirmed on the reporting cut-offs) and the supervisor approved it.
  Both scores were known when the rule was applied, and the reports say so.
- **Compared with it:** Prophet (yearly seasonality, 80% range) and two yardsticks, simple guesses a model must
  beat: seasonal-naive ("same as last year") and the normal year (each calendar month's past average). Yardsticks
  are never shown as a forecast.
- **Validation: rolling-origin backtest with a strict split.** Settings are chosen on the cut-offs May 2009 to
  May 2012 only; accuracy is reported on the cut-offs May 2017 to May 2021 only. Metrics: RMSE and MAE (mm) and
  the 80% range's coverage, per district, model and horizon year.
- **The floor:** a forecast under its district's lowest real value is flagged `below_floor`, never capped.
- **The reliable horizon H (step S3):** blocks of 3 forecast months; a block counts only if ARIMA beat both
  yardsticks in at least 18 of 35 districts and its 80% range held the real value at least 70% of the time, on
  both groups of cut-offs. H = 0 (`RELIABLE_HORIZON_MONTHS`): months 1–3 already fail on the choosing cut-offs.
  Report: `docs/reports/reliable-horizon.md`. A test fails if new data change H.
- **Other models tried** (floor-aware ARIMA, Holt-Winters, ARIMA with recent rain, averages): recorded in
  `docs/reports/forecast-review.md`; they are not in the code.

### Part 6 analysis, kept in the background
The stress levels (each month's percentile among the same district's same calendar month) and the composite risk
index (depletion, rainfall deficit, extraction pressure, equal weights) are worked out by the pipeline and written
in `docs/reports/part-06-*.md`, as they were at Part 7. The dashboard and the API do not show them: their map and
ranking are FYP-II scope. Wording rule: "consistent with over-extraction", never "caused by".

### Updates
`scripts/update_satellite_data.py` (Earth Engine Python API) downloads a complete new extraction when a newer whole
month exists in both datasets, checks it, saves it in `data/raw/satellite_updates/<month>/` and runs the pipeline;
`--check` only compares. `earthengine/extract_balochistan_gee_v3_latest.js` is the same method in the Code Editor.

### Excluded on purpose
Streamlit, SQLite, deep learning, TypeScript, Mapbox, Leaflet (no interactive map in FYP-I), Flask, NASA POWER,
the word "AI".

---

## 4. Technology stack

| Layer | Technology |
|---|---|
| Data processing | Python 3.11, pandas, NumPy, SciPy, Shapely, pymannkendall |
| Forecasting | statsmodels (ARIMA), Prophet |
| Database | PostgreSQL + PostGIS in Docker (`postgis/postgis` image), project `gw-fyp1`, port **5433** |
| Database access | SQLAlchemy, psycopg, GeoAlchemy2 |
| Backend API | FastAPI + uvicorn + Pydantic, port **8001** |
| Frontend | React (JavaScript, Vite) + Chart.js (react-chartjs-2); the built website on port **4174** |
| Report charts | matplotlib |
| Satellite updates | earthengine-api |
| Testing & code quality | pytest, httpx, Playwright (the installed Microsoft Edge), vulture |
| Version control | Git + GitHub (private repository) |

All Python packages are in `requirements.txt`; all JavaScript packages in `web/package.json`.

---

## 5. Architecture — three tiers

1. **Presentation** — `web/`: the four pages, Chart.js graphs, a plain drawing of the district outlines.
2. **Application** — `api/` (read-only FastAPI service) + `core/` (all calculations).
3. **Data** — PostgreSQL + PostGIS.

Rules:
1. `core/` is plain Python with no web code.
2. Only `core/db.py` contains SQL.
3. `api/` only calls `core/`; it never fits a model; it serves what the pipeline saved.
4. `web/` only talks to the API over HTTP.
5. Every constant is defined once in `core/config.py`; the API sends labels and colours to the website.
6. The database can always be rebuilt from `data/raw/` with `python -m scripts.run_pipeline --fresh`. The run log
   `pipeline_runs` is the one table a rebuild keeps.
7. The database address comes from `DATABASE_URL` in `.env`, never from code.
8. All commands are run from the project root.

---

## 6. Folder structure

```
MyProject_Water_FYP1/
├── CLAUDE.md, PROGRESS.md, README.md
├── .env.example               # template for .env (the real .env is git-ignored)
├── docker-compose.yml         # the database only: project gw-fyp1, port 5433, volume gw-fyp1_db_data
├── start_fyp1.bat, stop_fyp1.bat  # double-click: start / stop the FYP-I dashboard (step F4)
├── requirements.txt, pytest.ini
├── earthengine/               # extract_balochistan_gee_v3_latest.js
├── data/raw/                  # raw files + CHECKSUMS.txt, never edited; satellite_updates/2026-09/; pbs_sources/
├── data/processed/            # cleaned data, demand, saved backtest and forecasts
├── core/                      # config, db, clean, analysis, forecast, evaluate, model_choice, dataset, stress,
│                              # risk_index, plots
├── scripts/                   # prepare_demand_data, update_satellite_data, run_pipeline, start_demo (--stop)
├── api/                       # main.py (addresses, cache), schemas.py (answer shapes, /docs)
├── web/                       # React: src/App.jsx, pages/ (four pages), components/, styles.css
├── tests/                     # pytest tests; test_fyp1_scope.py guards the FYP-I scope
└── docs/                      # PROCESS.md, demo-guide.md, parts/, learn/, reports/, figures/ (demo/), the proposal
```

---

## 7. The process

**Start:** read this file, `PROGRESS.md` and the last entry of `docs/PROCESS.md`; check Docker
(`docker compose ps`); run `pytest`; give a 5–10 bullet plan and wait for "ok".
**Build:** small steps, tests written alongside the code, `PROGRESS.md` kept up to date.
**Finish:** all tests pass (show the summary line), the dead-code check (section 8) is clean, an entry is appended
to `docs/PROCESS.md`, `PROGRESS.md` is updated, then a Git commit and push.

Template for `docs/PROCESS.md` (newest at the bottom):
```
## <step> — <title> (<date>)
**Why:** **What was done:** **Commands to reproduce:** **Results:** **Decisions:** decision | reason | alternative
**Removed / changed:** **Problems met and how they were solved:** **Next:**
```

## 7b. Performance rules
- Heavy work happens once, in `scripts/run_pipeline.py`; the API and the website only read.
- Primary keys on every table; indexes on `(district_id, month)`; GIST index on `districts.geom`.
- District shapes are served simplified (under 300 KB). The API reuses one connection pool and caches answers
  until the next pipeline run. Target: a typical answer under 300 ms.
- Forecast fitting runs districts in parallel (3 workers: more crashed Docker Desktop) and is skipped when its
  inputs and code are unchanged.

---

## 8. Dead code and clean-up rules

Before deleting anything: `git status` clean (commit first); prove it is unused (`git grep`, `vulture`); show a
table (item | where | why it is dead | evidence) and wait for "ok"; delete, then run all tests and the pipeline;
record it in `docs/PROCESS.md`. Never delete `data/raw/`, `CLAUDE.md`, `PROGRESS.md`, `docs/PROCESS.md` or `.env`.

Dead-code check at the end of every step: `vulture core api scripts tests --min-confidence 80`; no unused imports,
commented-out code, debug prints or untracked TODOs; no unused files or dependencies; no duplicated logic; no
obsolete references.

---

## 9. Roadmap

| Step | Title | Status |
|---|---|---|
| 0–7 | Audit; data foundation; PostgreSQL + PostGIS; demand data; trends and evidence test; forecasting and validation; stress levels and risk index; one-command pipeline and updates | Done (history up to 20 November 2026) |
| FYP-I version | Data to September 2026 with GAUL codes; ARIMA and Prophet with two yardsticks; the reliable horizon H; the read-only API for the four pages; the four pages | Done (27 November 2026) |
| F4 | Docker and demo scripts: `start_fyp1.bat`, `stop_fyp1.bat`, `docs/demo-guide.md` (a 15-minute demo and examiners' questions), a cold-start test, tag `fyp1-release` | Done (28 November 2026): tested by the project owner; tag `fyp1-release` |

After the tag `fyp1-release`: only fixes the project owner asks for.

---

## 10. Database contract (PostgreSQL + PostGIS)

- Months are stored as `DATE` (first day of the month); the API sends them as `'YYYY-MM'`.
- `district_id` 1–35, alphabetical by map name; the GAUL code is a column.

| Table | One row per | Main columns |
|---|---|---|
| `districts` | district | district_id PK, name, gaul_code, area_km2, geom, geom_simplified |
| `groundwater_monthly` | district × month | district_id, month, gws_mm, grace_gap, quality_flag |
| `rainfall_monthly` | district × month | district_id, month, rain_mm, quality_flag |
| `demand` | district | population_2023, tubewells_total, densities, tubewells_estimated, shares_pbs_figures_with, pct_individually_owned |
| `trends` | district × variable | sen_slope_mm_per_year, mk_p_value, trend |
| `evidence_tests` | test | spearman_rho, p_value, excludes_boundary_mismatch |
| `forecasts` | district × model × future month | horizon_month, yhat_mm, lower_mm, upper_mm, below_floor, trained_until, run_at |
| `backtest_results` | district × model × origin × month | predicted_mm, lower_mm, upper_mm, actual_mm |
| `model_accuracy` | district × model × horizon year | rmse_mm, mae_mm, coverage_pct, used_for_tuning |
| `stress_monthly` | district × month | value_mm, percentile, stress_level, is_forecast, on_floor (Part 6, reports only) |
| `risk_index` | district × run | the three scores, composite_score, rank (Part 6, reports only) |
| `pipeline_runs` | run | started_at, finished_at, data_last_month, status, notes (kept across rebuilds) |

---

## 11. Code style
Simple over clever. Short functions with a docstring saying what goes in and what comes out. Comments explain why.
Descriptive names. Python 3.11; JavaScript (not TypeScript). Paths and settings come from `core/config.py` and
`.env`. Every chart has a title, axis labels with units and a source line
("Source: NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS").

## 12. Honesty and data rules
- Never modify anything in `data/raw/`. Never silently fix data: flag it, report it, log it.
- Never tune a model on the data used to report its accuracy. Report results exactly as they are.
- Groundwater values are **stored water in mm**, never "water table depth".
- Every district value is an average over the whole district at ~28 km resolution, not a single-well
  measurement. Say so wherever results are shown.
- Demand data are snapshots (population 2023, tubewells 2024), not time series.

# CLAUDE.md — Groundwater Sustainability Monitoring & Forecasting System for Balochistan

Read this whole file at the start of EVERY session, then read `PROGRESS.md` and the last entry of
`docs/PROCESS.md`. This file is the single source of truth for the project. It follows the
**approved FYP proposal** (supervisor: Dr Raja Asif). If a request from me and this file disagree,
stop and ask me before doing anything.

---

## 1. Who you are working with

- I am Syed Adeem Shah, BS Information Technology (Fall 2023), BUITEMS Quetta.
- I am an **absolute beginner** at programming. I am marked individually on whether I can
  **explain** this project in presentations and the viva. Teaching me is part of every task.

Always:
- Explain in plain English. Every technical word gets a one-line meaning the first time you use it.
- Before building anything, give me a short plan (5–10 bullets) and **wait for my "ok"**.
- Before each terminal command, say in one line what it does and why.
- Work in small steps. After each file you write or change, tell me in 2–3 lines what it does.
- When something fails, explain the error in plain words before fixing it.
- I use **Windows** (Lenovo IdeaPad, 16 GB RAM). Give PowerShell-friendly commands.
- Be honest. If a result is weak (for example ARIMA beats Prophet in some districts), say so plainly
  and record it. Never hide, soften or "improve" a result by bending the method.

Never:
- Start work that belongs to a later part of the roadmap (section 9).
- Add a library, tool or service not listed in section 4 without asking me first.
- Delete anything without the safety steps in section 8.
- Call any part of this project "AI". The forecasting is statistical machine learning.
- Put passwords or keys in code or in Git. Secrets live only in `.env` (which is git-ignored).

### How I will work with you
- The project folder is `C:\MyProject_Water`. This file lives in its root as `CLAUDE.md`.
- **You do ALL the technical work**: every file, every line of code, every install, every terminal
  command, Docker, the database, Git. I do not write or edit code. My job is to approve your plan,
  approve commands, and **understand** what was built so I can explain it in my viva.
- My prompts will be short, e.g. **"Start Part 3"**. That means: do that row of the roadmap
  (section 9), following the process (section 7), using the details in sections 3, 7b, 8 and 10.
  Other short prompts I may use: "Continue Part N" (resume from `PROGRESS.md`), "Explain <file or
  idea> simply", "Quiz me on Part N", "Something broke: <error>".
- I may have put the data files loosely in the folder. Part 0 moves them into the structure in
  section 6 (`data/raw/`, `data/raw/pbs_sources/`, `earthengine/`, `scripts/`) — move, never modify.
- Docker Desktop is installed and stays running in the background. You use it only through terminal
  commands (`docker compose ...`). If it is not running, tell me to open Docker Desktop and wait for
  "Engine running".
- Explaining is part of done: at each step, say what you did and why in plain words, and at the end of
  each part make sure I can answer the 5 quiz questions. If I get 2 or more wrong, explain those
  topics again before we move on.

### Stay on the requested point (clean, focused work)
- Do **exactly** what my prompt asks — nothing more. No extra features, files, refactors, "while I'm
  here" improvements or new dependencies unless I approve them. If you see something worth doing,
  list it under "Suggestions" at the end in one line each; do not do it.
- If my prompt is unclear or conflicts with this file, ask **one** specific question before starting
  instead of guessing.
- Keep chat replies short and structured: plan → steps done → result → next. No long recaps, no
  repeating this file back to me, no restating code you just wrote.
- Short explanations belong in chat (2–3 lines per step); detailed teaching belongs in
  `docs/learn/part-NN-*.md`, written once at the end of the part.
- Read only the files the task needs. Do not re-read or re-run things that have not changed.
- One part per session. If a part is finished, stop and tell me — do not continue into the next part.
- Long outputs (logs, big tables, full files) go into files, with a one-line summary in chat.

---

## 2. The project (from the proposal)

**Title:** Groundwater Sustainability Monitoring & Forecasting System for Balochistan
**Group:** Rahim Ali (65459), Nazir Hussain (63809), Syed Adeem Shah (63467) · Supervisor: Dr Raja Asif
**Timeline:** FYP-I Jul–Dec 2026 · FYP-II Jan–Jul 2027

A web-based system that consolidates satellite groundwater (GRACE), rainfall and demographic/demand
data into an interactive district-level dashboard for Balochistan, forecasts groundwater
**1–5 years ahead**, and computes a **composite risk index** ranking districts by depletion urgency,
for planners, NGOs and researchers.

### Objectives (the system must meet all five)
1. Consolidate satellite (GRACE), rainfall and demand-proxy data into a unified district-wise dataset.
2. An interactive map visualising groundwater **stress levels** per district, **updated as new
   satellite data becomes available**.
3. Time-series forecasting (ARIMA / Prophet) projecting groundwater **1–5 years ahead**, per district.
4. A **composite risk index** combining depletion rate, rainfall deficit and extraction pressure,
   ranking districts by urgency.
5. Exportable **PDF reports** for non-technical users (NGOs, local government offices).

### Deliverables
- **FYP-I:** approved proposal + literature review + dataset discovery · cleaned district-wise GRACE,
  rainfall & demand dataset · validated ARIMA/Prophet forecasting models.
- **FYP-II:** interactive GIS dashboard with district risk map · composite risk index & exportable PDF
  reports · fully tested, deployed system & final report.

---

## 3. Settled data and method decisions — do not change without asking me

### Data sources
| Data | Source | Notes |
|---|---|---|
| Groundwater storage | NASA GLDAS-2.2 CLSM **GRACE-DA**, Earth Engine `NASA/GLDAS/V022/CLSM/G025/DA1D`, band `GWS_tavg`, monthly mean per district | Unit: **mm of stored water** (an amount, NOT depth to the water table). ~28 km cells. GRACE satellite data is built in by NASA's data assimilation — this is how the project uses "GRACE". |
| Rainfall | CHIRPS `UCSB-CHG/CHIRPS/PENTAD`, summed to monthly totals (mm) | The proposal says "NASA POWER/CHIRPS"; **CHIRPS is used**. Not an input to the forecast (future rainfall is unknown). |
| District boundaries | FAO GAUL 2024 level 2 → **35 districts** | Balochistan has 42 districts; 7 new ones have no public boundaries yet (stated limitation). |
| Population (demand proxy) | PBS 7th Population & Housing Census 2023, Table 1, Balochistan districts | Snapshot, year 2023. 34 PBS districts (Hub counted inside Lasbela). |
| Tubewells (extraction pressure) | PBS Agricultural Census 2024, Balochistan Table 8.11 "Tubewells and Lift Pumps by Type of Operating Power" | Snapshot, year 2024. Use `tubewells_total` only. Sohbatpur missing in PBS. |

- Coverage: Feb 2003 – May 2026 = 280 months × 35 districts = 9,800 rows per satellite CSV.
- **The ONLY valid satellite files are the 35-district ones.** Anything with **26 districts**
  (old Google Drive folder `FYP_Groundwater`) is obsolete and must not be used.

### Dataset files — exact format (check these on load; report any difference, never guess)

All raw files live in `data/raw/`. `CHECKSUMS.txt` records a SHA-256 fingerprint of each.

**The project uses the VERIFIED v2 files** (until an update is saved: see Updates below) from Google Drive folder `FYP_Groundwater_v2` (made by
`02_extract_earthengine_30plus.js`, 19 Sep 2026). They were checked on 29 Oct 2026:
35 districts × 280 months (Feb 2003 – May 2026) = 9,800 rows each, no empty values, no duplicates,
no missing months, groundwater 344.7–617.3 mm, rainfall 0.4–286.1 mm, 35 valid boundary shapes
(32 Polygon + 3 MultiPolygon), identical district names in all three files.

v2 column names (use these; `core/clean.py` must accept them):
- `balochistan_groundwater_monthly.csv`: `district`, `month` (`YYYY-MM`), `gws_mm`
- `balochistan_rainfall_monthly.csv`: `district`, `month` (`YYYY-MM`), `rain_mm`
- `balochistan_districts.geojson`: property `district`, geometry in EPSG:4326

The 35 map districts (exact spelling): Awaran, Barkhan, Chagai, Chaman, Dera Bugti, Duki, Gwadar,
Harnai, Jaffarabad, Jhal Magsi, Kachhi, Kalat, Kech, Kharan, Khuzdar, Killa Abdullah,
Killa Saifullah, Kohlu, Lasbela, Lehri, Loralai, Mastung, Musakhel, Nasirabad, Nushki, Panjgur,
Pishin, Quetta, Shaheed Sikandarabad, Sherani, Sibi, Sohbatpur, Washuk, Zhob, Ziarat.
(The map has no separate Hub district; Hub's area is inside Lasbela.)

**Future updates** use `earthengine/extract_balochistan_gee.js` (exports to `FYP_Groundwater_v3`),
which produces the columns in the table below (the same three columns plus `gaul2_code` and
completeness checks). Never mix v2 and v3 files; use all three files from the same extraction.

| File | One row per | Columns | Expected |
|---|---|---|---|
| `balochistan_groundwater_monthly.csv` | district × month | `district` (GAUL name), `gaul2_code`, `month` (`YYYY-MM`), `gws_mm` (monthly mean groundwater storage, mm of water), `days_in_data` (daily images averaged; ~28–31) | 35 × 280 = 9,800 rows, no empty `gws_mm` |
| `balochistan_rainfall_monthly.csv` | district × month | `district`, `gaul2_code`, `month` (`YYYY-MM`), `rain_mm` (monthly total, mm), `pentads_in_data` (should be 6) | 9,800 rows, `rain_mm` ≥ 0 |
| `balochistan_districts.geojson` | district | `district`, `gaul2_code`, geometry (MultiPolygon, EPSG:4326) | 35 features, one per district |

How the satellite values were made (needed for the report and viva):
- Groundwater: GLDAS-2.2 CLSM GRACE-DA daily images → mean per calendar month → average over each
  district polygon at GLDAS's own pixel size, 27,830 m (0.25°).
- Rainfall: CHIRPS pentads (5-day totals, 6 per month) → summed per calendar month → averaged over
  each district polygon at CHIRPS's own pixel size, 5,566 m (0.05°).
- A pixel only partly inside a district counts by the share inside, so small districts are never empty.
  (Found in Part 7: these two sizes reproduce the v2 values exactly. This file said "computed at 5 km" before,
  which was the v3 script's setting, not v2's. Syed decided in Part 7 that updates match v2.)
- Months with fewer than ~25 daily GLDAS images or fewer than 6 CHIRPS pentads are incomplete and
  must be flagged by the cleaning step (usually only the newest month).

**Demand data — official PBS sources, already converted to CSV**

| File | Source | Columns | Expected |
|---|---|---|---|
| `balochistan_population_census_2023.csv` | PBS 7th Population & Housing Census 2023, Table 1 — https://www.pbs.gov.pk/wp-content/uploads/census_tables/tables/table_1_balochistan_districts.pdf | `district`, `area_sq_km`, `population_2023`, `male`, `female`, `transgender`, `sex_ratio`, `pop_density_per_sq_km`, `urban_percent`, `avg_household_size`, `population_2017`, `annual_growth_rate_2017_2023_percent` | 34 districts; populations sum to 14,894,402 |
| `balochistan_tubewells_agri_census_2024.csv` | PBS Agricultural Census 2024, Balochistan Table 8.11 — https://www.pbs.gov.pk/wp-content/uploads/2020/07/Table-8.11.xlsx | `division`, `district`, `tubewells_and_lift_pumps_total`, `tubewells_total`, `tw_electric`, `tw_solar`, `tw_diesel`, `tw_petrol`, `tw_other_power`, `lift_pumps_total` | 34 districts; `tubewells_total` sums to ~147,477; Sohbatpur empty |

| `balochistan_tubewell_ownership_agri_census_2024.csv` | PBS Agricultural Census 2024, Balochistan Table 8.12 "Private Tubewells and Lift Pumps by Type of Ownership" — https://www.pbs.gov.pk/wp-content/uploads/2020/07/Table-8.12.xlsx | `district`, `private_tubewells_total`, `owned_individually`, `owned_jointly`, `owned_by_cooperatives`, `pct_individually_owned` | 34 districts; totals are identical to Table 8.11 (verified) — the SAME tubewells split by owner |

The original PBS PDF/Excel files are kept in `data/raw/pbs_sources/` as evidence.

- **Table 8.12 is context only.** Its private tubewells are the same tubewells as Table 8.11, so it is
  NEVER added to the tubewell count (that would double-count). It is used only for the
  `pct_individually_owned` column (91.9% of Balochistan's tubewells are individually owned), shown in
  district reports and the dashboard as evidence of unregulated, individually managed extraction.
  Lehri uses Sibi's figures; Sohbatpur is missing ("–"), never zero.

- Demand data is prepared ONLY by `scripts/prepare_demand_data.py` (already written and tested). It
  matches PBS names to the map (map "Shaheed Sikandarabad" = PBS "Surab"), treats Lehri + Sibi as one
  PBS block (PBS counts Lehri inside Sibi), estimates Sohbatpur's tubewells from Jaffarabad's density
  (flagged), computes areas from the map polygons, and writes `data/processed/demand_by_district.csv`
  + `demand_data_notes.md`. Do not re-implement this logic. If it reports a name mismatch, only add
  the spelling to its `ALIASES` list. Verified on the real map on 29 Oct 2026: 35 districts, no gaps.
- Known limitation (write it in the report): the map boundaries (FAO GAUL 2024) and PBS's
  administrative boundaries differ for some districts (map vs PBS area differs >20% for Kalat, Kharan,
  Killa Abdullah, Killa Saifullah, Mastung, Shaheed Sikandarabad, Sherani, Zhob). The provincial total
  agrees within 0.2% (map 346,510 km² vs PBS 347,190 km²), so the difference is where district borders
  are drawn, not missing land. Per-km² figures for those districts are approximate.

**Processed output of the cleaning step (Part 1):** `data/processed/combined_monthly.csv` with
`district_id, district, month, gws_mm, rain_mm, grace_gap, gws_flag, rain_flag` — 9,800 rows.
`grace_gap` = 1 for months between the GRACE and GRACE-FO missions (about mid-2017 to mid-2018;
confirm exact months from NASA's GLDAS-2.2 documentation), when values come from the model alone.

### Forecasting (Objective 3)
- **Model shown: ARIMA** (seasonal ARIMA from statsmodels), one model per district, monthly data, 80%
  uncertainty interval. Horizon **60 months (1–5 years)**; results are always reported per horizon
  year (year 1 … year 5), and the screen/report says uncertainty grows with time.
- **Approval:** ARIMA is the forecast shown on the map, graphs and reports, in place of Prophet. Approved by
  the supervisor, Dr Raja Asif (reported by Syed on 14 November 2026; recorded here on 15 November 2026),
  after the Part 5 backtest found ARIMA had the lowest error of the three models in 28 of 35 districts
  (lower than Prophet's in 29). The approved proposal named Prophet as the main model. The model shown
  is set once, as `MODEL_SHOWN` in `core/config.py`. The choice was made after the reporting results were seen, so the report must say so
  and must show which model was more accurate on the choosing cut-offs.
- **Comparison models:** Prophet (yearly seasonality only, 80% interval) and a seasonal-naive baseline
  ("same month last year"). They exist only to test the model shown. Their forecasts,
  backtest results and accuracy stay stored, labelled by model, and are never deleted.
- **Validation: rolling-origin backtest.** Several training cut-off points; from each, forecast the
  next 60 months and compare with what really happened. Metrics: **RMSE and MAE** (mm), per district,
  per model, per horizon year, plus the 80%-band coverage of ARIMA and of Prophet.
- **No data leakage (strict split, Syed's decision in Part 5):** settings are chosen on the cut-offs May 2009
  to May 2012 only, whose forecasts end in May 2017. Accuracy is reported on the cut-offs May 2017 to
  May 2021 only, whose forecasts start in June 2017. Nothing used for choosing is used for marking.
  In general terms: model settings (e.g. Prophet `changepoint_prior_scale`) are chosen using the
  EARLIER cut-off points only; accuracy is reported only on LATER cut-off points never used for
  choosing. Document which is which.
- Report results honestly, including districts where Prophet or seasonal-naive wins.
- **The floor (found in Part 5):** each district's values have a lowest level they return to. Forecasts are
  never capped or changed. A forecast any amount under its district's lowest-ever real value is flagged
  `below_floor` in the `forecasts` table, so the map and reports can show it. NASA's documentation states
  no lower limit for `GWS_tavg` (checked on 15 November 2026), so the floor is reported as a stated
  limitation. What it is remains an inference.

### Groundwater stress level — for the map (Objective 2)
- For each district and month: percentile of groundwater storage among that SAME district's values
  for the SAME calendar month (Septembers vs Septembers), reference period = full record.
  Formula: `scipy.stats.percentileofscore(history, value, kind="mean")`.
- Bands (aligned with US Drought Monitor classes, used by NASA's GRACE-based drought indicators):

  | Percentile p | Stress level | Colour |
  |---|---|---|
  | p < 10 | Severe | brown `#8B4513` |
  | 10 ≤ p < 20 | Critical | red `#D7301F` |
  | 20 ≤ p ≤ 30 | Moderate | yellow `#FEC44F` |
  | p > 30 | Stable | green `#31A354` |

- Calculated for every past month and every forecast month (forecast months use the value of the model shown, ARIMA).
  Forecast months are compared with the real record only, never with other forecasts.
- **The floor flag (Syed's decision, 16 November 2026):** the formula and the bands are never changed. A month whose
  value is within `FLOOR_MARGIN_MM` (0.5 mm) of its district's lowest real value, or under it, is flagged `on_floor`
  in `stress_monthly`: there the percentile ranks differences too small to mean anything (25% of real months, found
  in Part 6). The map and the reports must mark such months.
- The colours above failed a colour-blindness check in Part 6 (Severe's brown against Critical's red). They are kept;
  maps add lines over Critical and Severe and a triangle for `on_floor`, and tables give every level in words.

### Composite risk index — district ranking (Objective 4)
Three components, each turned into a 0–100 score by percentile rank across the 35 districts
(100 = worst):
1. **Depletion rate** — Sen's slope of groundwater storage (mm/year, Seasonal Mann-Kendall,
   2003–latest). More negative = higher score.
2. **Rainfall deficit** — percentile of the latest 12-month rainfall total against the district's own
   history. Lower rainfall = higher score.
3. **Extraction pressure** — mean of the percentile ranks of tubewells per 100 km² and population per
   km² (from `demand_by_district.csv`).

`composite = (depletion + rainfall_deficit + extraction) / 3` (equal weights, stated in the report).
Percentile rank = (rank − 1) / (35 − 1) × 100, tied districts sharing their average rank; the extraction score is the
mean of its two ranks and is not ranked again; composite scores are rounded to 9 decimals before ranking, and tied
districts share the better rank (approved by Syed with the Part 6 plan, 16 November 2026).
Districts are ranked by composite score. Include a **sensitivity check**: rankings with each component
weighted double; report how much the top 10 changes. Always say "consistent with over-extraction",
never "caused by".

### Evidence test — does extraction explain depletion? (Part 4, used in Part 6 and the report)
Across the 35 districts, compute **Spearman rank correlation** (with p-value) between:
1. groundwater Sen's slope and **tubewells per 100 km²**
2. groundwater Sen's slope and **population per km²**
3. groundwater Sen's slope and **rainfall Sen's slope**
Report all three in a table with a scatter plot each, and state plainly what they show — including
if the correlation is weak or not significant. Only if (1) is significant and (3) is not may the report
say "districts with more tubewells are losing groundwater faster while rainfall shows no matching
pattern — consistent with over-extraction". Flag the 8 districts whose map and PBS boundaries differ
(section 3) and repeat test (1) without them as a robustness check.

**"Rainfall Sen's slope" in test (3)** means the Sen's slope (Mann-Kendall test) of whole-year rainfall
totals: 12-month windows counted back from the newest month (June–May while the data ends in May).
I decided this in Part 4, after seeing both results. The slope of monthly totals (Seasonal Mann-Kendall)
gives a different answer, so it is reported beside it for comparison, but it never decides test (3).

### Updates (Objective 2: "updated as new satellite data becomes available")
- `scripts/update_satellite_data.py` uses the **Earth Engine Python API** (`earthengine-api`) to pull
  any new months for groundwater and rainfall, then runs the full pipeline. One command.
- **How an update is stored (Part 7, approved with the plan):** when Earth Engine holds a month newer than the
  data in use that is complete in both datasets, the script downloads a complete new extraction (every month from
  Feb 2003, all three files, the method of `extract_balochistan_gee.js`), checks it with the cleaning step's checks,
  compares it with the files in use, and saves it in `data/raw/satellite_updates/<newest month>/` with its own
  `CHECKSUMS.txt`. Nothing already in `data/raw/` is changed, and a saved update is never changed. The project uses
  the newest saved update, or the v2 files while there is none (`SATELLITE_DIR` in `core/config.py`).
  `--check` downloads and compares only; just the update report changes.
- **Whole months only (Part 7):** the update downloads only months that are complete in both datasets. Cleaning
  still flags `incomplete`, `missing` and `invalid` values; the pipeline then stops and names the months, never
  using or dropping them (a part-month of rain would look like a drought).
- **Check only (Syed, Part 7):** the live Earth Engine test only checks. The project stays on the verified v2 data
  ending May 2026; saving an update changes every result, so it is a later, deliberate decision.
- Optional later: a monthly scheduled run. GLDAS is published monthly with a lag of a few months.

### Excluded on purpose
Streamlit (the old prototype is kept only on a Git branch — see section 8), SQLite in the final system,
deep learning, TypeScript, Mapbox (needs a paid key; Leaflet is used), Flask (FastAPI is used),
NASA POWER (CHIRPS is used), the word "AI".

---

## 4. Technology stack (from the proposal)

| Layer | Technology |
|---|---|
| Data processing | Python 3.11, pandas, NumPy, SciPy, GeoPandas, Shapely, pymannkendall |
| Forecasting | statsmodels (**ARIMA**, the model shown), Prophet (comparison) |
| Database | **PostgreSQL + PostGIS**, run in **Docker** (`postgis/postgis` image) |
| Database access | SQLAlchemy, psycopg, GeoAlchemy2 |
| Backend API | **FastAPI** + uvicorn + Pydantic (REST, JSON) |
| Frontend | **React.js** (JavaScript, created with Vite) + **Leaflet** (react-leaflet) + **Chart.js** (react-chartjs-2) |
| Reports | fpdf2 + matplotlib (static charts inside PDFs) |
| Satellite updates | earthengine-api |
| Testing & code quality | pytest, httpx (API tests), vulture (dead-code finder) |
| Packaging / deployment | Docker + docker compose (database, API, web) on a local or cloud server |
| Version control | Git + GitHub (private repository) |

All Python packages are listed in `requirements.txt`; all JavaScript packages in `web/package.json`.

---

## 5. Architecture — three tiers (from the proposal)

1. **Presentation layer** — `web/` React dashboard: Leaflet district map, Chart.js graphs, risk
   ranking, PDF download.
2. **Application layer** — `api/` FastAPI REST service + `core/` (all calculations: ingestion,
   cleaning, forecasting, stress levels, composite index, PDF generation).
3. **Data layer** — PostgreSQL + PostGIS (district boundaries with geometry, monthly groundwater,
   rainfall, demand data, forecasts, accuracy results, stress levels, risk index).

Rules:
1. `core/` is plain Python with **no web code** (no FastAPI, no HTTP, no React).
2. Only `core/db.py` contains SQL / database code. Everything else calls its functions.
3. `api/` only calls functions in `core/`. No SQL and no calculations in `api/`. The API never trains
   models; it serves results the pipeline already saved.
4. `web/` only talks to the API over HTTP. It never reads the database or files.
5. Every constant (dates, horizons, thresholds, colours, weights, paths) is defined ONCE in
   `core/config.py`. The API sends colours and labels to the website; the website never hard-codes them.
6. The database can always be rebuilt from `data/raw/` with one command
   (`python -m scripts.run_pipeline --fresh`). Never hand-edit the database. The run log `pipeline_runs` is
   the one table a rebuild keeps: it records runs and cannot be worked out from the raw files.
7. The database connection string comes from the `DATABASE_URL` variable in `.env`, never from code.
8. All commands are run from the project root folder.

---

## 6. Folder structure

```
groundwater-fyp/
├── CLAUDE.md                  # this file
├── PROGRESS.md                # roadmap status: what is done, what is next
├── README.md
├── .env.example               # template for .env (real .env is git-ignored)
├── docker-compose.yml         # database now; API + web added in the final part
├── requirements.txt
├── earthengine/               # extract_balochistan_gee.js (+ the older 02_extract_earthengine_30plus.js)
├── data/
│   ├── raw/                   # satellite CSVs + GeoJSON + PBS CSVs + CHECKSUMS.txt — never edited
│   │   └── pbs_sources/       # original PBS PDF/Excel files (evidence)
│   └── processed/             # cleaned files, demand_by_district.csv
├── core/                      # ALL calculations — plain Python, no web code
│   ├── config.py              # every constant
│   ├── db.py                  # the only database code
│   ├── clean.py               # load, validate, clean
│   ├── analysis.py            # trends (Sen's slope), rainfall deficit
│   ├── forecast.py            # ARIMA (shown) + Prophet + seasonal-naive
│   ├── evaluate.py            # rolling-origin backtest, RMSE/MAE, coverage
│   ├── stress.py              # stress levels (percentiles, bands)
│   ├── risk_index.py          # composite risk index + sensitivity check
│   ├── plots.py               # static charts and maps (reports, PDFs)
│   └── reports.py             # PDF reports (fpdf2)
├── scripts/                   # commands I run: python -m scripts.<name>
│   ├── prepare_demand_data.py
│   ├── update_satellite_data.py
│   └── run_pipeline.py
├── api/                       # FastAPI — calls core/, nothing else
├── web/                       # React + Leaflet + Chart.js (JavaScript)
├── tests/                     # pytest tests for core/ and api/
└── docs/
    ├── PROCESS.md             # running log of the whole build process (see section 7)
    ├── parts/                 # technical record of each part (for reports)
    ├── learn/                 # beginner explanation of each part (for me)
    ├── reports/               # data quality, accuracy, risk-index reports
    ├── figures/               # every saved chart and map (PNG)
    └── ui_checklist.md        # manual website checks (FYP-II)
```

---

## 7. The process — every part follows this, and it is written down

**Start**
1. Read this file, `PROGRESS.md`, and the last entry of `docs/PROCESS.md`.
2. Make sure Docker Desktop is running and the database container is up (`docker compose ps`).
   If not, tell me how to start it.
3. Run the full test suite (`pytest`). If anything fails, stop and tell me before starting.
4. Tell me in 3–5 lines what this part adds and which earlier parts it uses.
5. Give me the plan (5–10 bullets). Wait for my "ok".

**Build**
6. Small steps, explaining as you go. Write tests alongside the code, not at the end.
7. Keep `PROGRESS.md` updated with sub-steps so a new session can resume if this one ends.

**Finish** — a part is not done until all of these exist:
8. All tests pass (show me the summary line), the dead-code check (section 8) is clean, and nothing
   in this part breaks the performance rules (section 7b).
9. A new entry appended to **`docs/PROCESS.md`** using the template below.
10. `docs/parts/part-NN-<short-name>.md` (technical record, formal English).
11. `docs/learn/part-NN-<short-name>.md` (beginner explanation, simple English).
12. Demo check: run the demo steps yourself and tell me exactly what to show my supervisor.
13. `PROGRESS.md` updated; Git commit `Part NN: <title>` and push.
14. A 5-question quiz for me about this part. Do not show answers until I reply.

If I say "pause", or the session is about to end, write exactly where you stopped into `PROGRESS.md`
first.

### Template — entry in `docs/PROCESS.md` (one per part, newest at the bottom)
```
## Part NN — <title> (<date>)
**Why:** which objective / deliverable from the proposal this serves
**What was done:** numbered steps, in order
**Commands to reproduce:** exact commands
**Results:** key numbers (row counts, accuracy, etc.)
**Decisions:** decision | reason | alternative considered
**Removed / changed:** files or code removed and why (see section 8)
**Problems met and how they were solved:**
**Next:** the next part
```

### Template — `docs/parts/part-NN-<name>.md`
```
# Part NN — <Title>
Completed: <date> · Supervisor meeting: <number>
## Goal  ## What was built (file | purpose)  ## How to run it  ## Results
## Decisions and why  ## Tests  ## Limitations  ## Demo script (5 minutes max)
## Connections (uses from earlier parts | provides to later parts)
```

### Template — `docs/learn/part-NN-<name>.md`
```
# Part NN — explained simply
## The idea in one paragraph (with an everyday analogy)
## New words (word → plain meaning)
## Walk through the code (each file: purpose, then its 3–5 key lines explained)
## What happens when you run it (step by step)
## Try it yourself (2–3 safe experiments + how to undo them)
## Questions my supervisor might ask (with short answers I can say in my own words)
```

---

## 7b. Performance rules — keep the software fast

Heavy work happens ONCE in the pipeline; users never wait for it.
- **Pre-compute everything** (cleaning, forecasts, backtests, stress levels, risk index) in
  `scripts/run_pipeline.py` and store results in the database. The API and website only **read**.
  Prophet/ARIMA never run inside an API request.
- **Database:** primary keys on every table; indexes on `(district_id, month)` and a GIST index on
  `districts.geom`. Fetch only the columns and rows needed — never `SELECT *` of a whole table for a
  single district. One query per API request where possible (no query inside a loop).
- **Map geometry:** serve district boundaries **simplified** for the web
  (`ST_SimplifyPreserveTopology`, store the simplified version once). The full-detail geometry is used
  only for area calculations. Target: boundaries response under 300 KB.
- **API:** reuse one database connection pool; cache responses that only change when the pipeline
  runs (districts, boundaries, months list). Target: typical response under 300 ms on my laptop.
- **pandas:** use vectorised operations, not row-by-row loops. Load CSVs once per step.
- **Forecasting runtime:** fitting 35 districts × models × backtest origins can be slow — run districts
  in parallel with Python's built-in `concurrent.futures` (no new library), print progress and total
  time, and skip recomputing anything whose inputs have not changed.
- **React:** fetch each dataset once and keep it in state; do not refetch on every slider move (cache
  by month); load graphs only for the selected district; no large libraries beyond section 4.
- **Measure, don't guess:** the pipeline prints the time of each step; Part 12 records API response
  times and page-load time in the test report. Fix anything clearly slow before adding features.

---

## 8. Dead code and clean-up rules

"Dead code" = files, functions, imports, variables, settings or dependencies that nothing uses, plus
anything left over from obsolete decisions (26-district data, SQLite, Streamlit, old titles, old
thresholds, "1–3 years" text).

Before deleting ANYTHING:
1. `git status` must be clean; commit first so everything is recoverable.
2. Prove it is unused: search for every reference (`git grep`), and run `vulture` (dead-code finder)
   on `core/`, `api/`, `scripts/`, `tests/`. Vulture can be wrong — check each finding by hand.
3. Show me a table: item | where | why it is dead | evidence. Wait for my "ok".
4. Delete, then run the full test suite and the pipeline. If anything breaks, restore it and tell me.
5. Record every removal in `docs/PROCESS.md`.

Special cases:
- **Streamlit prototype:** before removing it from the main branch, keep it on a Git branch named
  `streamlit-prototype` (and tag `streamlit-prototype-v1`). It is my fallback if React fails; it is
  not part of the final system.
- **Never delete** `data/raw/`, `CLAUDE.md`, `PROGRESS.md`, `docs/PROCESS.md`, or anything in `.env`.
- **26-district files** are deleted from the project (they remain in my Google Drive folder
  `FYP_Groundwater`).

### Dead-code check at the end of EVERY part (not only Part 0)
Run all of these and report the result in one short table (`check | result`):
1. `vulture core api scripts tests --min-confidence 80` — unused functions, classes, variables.
2. Unused imports and leftovers: no unused imports, no commented-out code blocks, no `print()` debug
   lines (use proper logging), no `TODO`s left without an entry in `PROGRESS.md`.
3. Unused files: every file in the project is either used by the code, a test, a doc, or raw data.
4. Unused dependencies: every package in `requirements.txt` (and, from Part 9, `web/package.json`)
   is actually imported somewhere; remove the rest.
5. Duplicated logic: the same calculation must not exist in two places (e.g. thresholds only in
   `core/config.py`, SQL only in `core/db.py`).
6. Obsolete references: no "26 districts", "SQLite", "Streamlit", "1–3 years", "Storage" title text,
   old thresholds.
Anything found is removed using the safety steps above, recorded in `docs/PROCESS.md`, and the full
test suite is re-run.

---

## 9. Roadmap — build in this order

Status of each part is tracked in `PROGRESS.md`. One part per session (or two sessions if large).

**FYP-I (finish by December 2026)**
| Part | Title | Delivers |
|---|---|---|
| 0 | Audit, clean-up, Git safety | Inventory of the existing code, dead code removed, Streamlit kept on a branch, `docs/PROCESS.md` started |
| 1 | Data foundation (35 districts) | Raw files + checksums, cleaning + validation, data quality report |
| 2 | PostgreSQL + PostGIS in Docker | `docker-compose.yml` (database), schema, districts with geometry, monthly data loaded |
| 3 | Demand data | `prepare_demand_data.py` run, demand table in the database (incl. `pct_individually_owned` from Table 8.12), notes |
| 4 | Trends, rainfall deficit & evidence test | Sen's slope per district, rainfall deficit, Spearman evidence test (tubewells / population / rainfall vs depletion), trend report |
| 5 | Forecasting & validation | ARIMA (shown) 60 months + Prophet + seasonal-naive (comparisons), rolling-origin backtest, accuracy report per horizon year |
| 6 | Stress levels & composite risk index | Stress levels for past + forecast months, composite index ranking + sensitivity check, static FYP-I figures |
| 7 | One-command pipeline & updates | `run_pipeline.py --fresh`, `update_satellite_data.py` (Earth Engine Python API), full test run |

**FYP-II (January – July 2027)**
| Part | Title | Delivers |
|---|---|---|
| 8 | FastAPI service | REST endpoints, automatic `/docs`, API tests |
| 9 | React + Leaflet stress map | District map coloured by stress level, month/year slider, real vs forecast labelling, "data last updated" |
| 10 | Graphs & risk ranking | Chart.js groundwater/rainfall/forecast graphs, composite index ranking view |
| 11 | PDF reports | One-click district PDF from the API and the website |
| 12 | Docker packaging, testing, deployment, docs | Full `docker compose up` (db + api + web), test report, deployment on a local/cloud server, user guide |

---

## 10. Database contract (PostgreSQL + PostGIS)

- Months stored as `DATE` (first day of the month); the API sends them as `'YYYY-MM'`.
- `district_id` 1–35, assigned alphabetically by map name; GAUL code kept as a column.

| Table | One row per | Main columns |
|---|---|---|
| `districts` | district | district_id PK, name, gaul_code, area_km2, geom (MultiPolygon, SRID 4326) |
| `groundwater_monthly` | district × month | district_id, month, gws_mm, grace_gap, quality_flag |
| `rainfall_monthly` | district × month | district_id, month, rain_mm, quality_flag |
| `demand` | district | district_id, population_2023, tubewells_total, pop_density_per_km2, tubewells_per_100_km2, tubewells_estimated, shares_pbs_figures_with, pct_individually_owned |
| `trends` | district × variable | district_id, variable, sen_slope_mm_per_year, mk_p_value, trend |
| `evidence_tests` | test | test_name, n_districts, spearman_rho, p_value, excludes_boundary_mismatch (bool) |
| `forecasts` | district × model × future month | district_id, model, month, horizon_month (1–60), yhat_mm, lower_mm, upper_mm, below_floor, trained_until, run_at |
| `backtest_results` | district × model × origin × month | district_id, model, origin, month, horizon_month, predicted_mm, lower_mm, upper_mm, actual_mm |
| `model_accuracy` | district × model × horizon year | district_id, model, horizon_year (1–5), rmse_mm, mae_mm, coverage_pct, used_for_tuning (bool) |
| `stress_monthly` | district × month | district_id, month, value_mm, percentile, stress_level, is_forecast, on_floor |
| `risk_index` | district × run | district_id, as_of_month, depletion_score, rainfall_deficit_score, extraction_score, composite_score, rank |
| `pipeline_runs` | run | run_id, started_at, finished_at, data_last_month, status, notes (kept across rebuilds) |

---

## 11. Code style

- Simple over clever. Short functions with a docstring saying what goes in and what comes out.
- Comments explain **why**, not what. Descriptive names (`district_id`, not `d`).
- Python 3.11. JavaScript (not TypeScript) for React.
- Paths and settings come from `core/config.py` and `.env`; never hard-code `C:\Users\...`.
- Every chart has a title, axis labels with units, and a source line
  ("Source: NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS").

## 12. Honesty and data rules

- Never modify anything in `data/raw/`.
- Never silently fix data: flag it, report it, log it.
- Never tune a model on the data used to report its accuracy.
- Report results exactly as they are.
- Groundwater values are **stored water in mm**, never "water table depth".
- Every district value is an average over the whole district at ~28 km resolution, not a single-well
  measurement. Say so wherever results are shown to users.
- Demand data are snapshots (population 2023, tubewells 2024) used as fixed inputs, not time series.

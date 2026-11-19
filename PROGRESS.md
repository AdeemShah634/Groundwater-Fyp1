# Progress

Last updated: 20 November 2026

## Roadmap status

| Part | Title | Status |
|---|---|---|
| 0 | Audit, clean-up, Git safety | Done (2 Nov 2026) |
| 1 | Data foundation (35 districts) | Done (2 Nov 2026) |
| 2 | PostgreSQL + PostGIS in Docker | Done (2 Nov 2026) |
| 3 | Demand data | Done (2 Nov 2026) |
| 4 | Trends, rainfall deficit & evidence test | Done (3 Nov 2026) |
| 5 | Forecasting & validation | Done (12 Nov 2026). Revised 15 Nov 2026: ARIMA is the model shown; `below_floor` flag added. Audited 15 Nov 2026: 10 checks, 4 record fixes |
| 6 | Stress levels & composite risk index | Done (16 Nov 2026). `on_floor` flag added (Syed's decision) |
| 7 | One-command pipeline & updates | Done (20 Nov 2026). Update tested as a check only (Syed's decision); updates use the v2 pixel sizes, 27,830 m and 5,566 m (Syed's decision), and reproduce all past values exactly |
| 8 | FastAPI service | **Next** |
| 9 | React + Leaflet stress map | Not started |
| 10 | Graphs & risk ranking | Not started |
| 11 | PDF reports | Not started |
| 12 | Docker packaging, testing, deployment, docs | Not started |

## Environment

- Python 3.11.9 in `.venv` (git-ignored). Run Python as `.\.venv\Scripts\python.exe`. The laptop's default `python` is still 3.13 and is not used for this project.
- Rebuild the environment: `python -m venv .venv`, then `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` (use Python 3.11 for the first command).
- Git branch `main`, connected to the private GitHub repository as `origin`.
- Database: `docker compose up -d --wait` starts it; `.\.venv\Scripts\python.exe -m scripts.prepare_demand_data` remakes the demand file; `.\.venv\Scripts\python.exe -m core.db` rebuilds its tables. The settings and password are in `.env` (git-ignored). On a new computer, copy `.env.example` to `.env` and set a password.
- Forecasts: `.\.venv\Scripts\python.exe -m core.evaluate` remakes the forecast result files, the accuracy report and its charts. It takes about 3 minutes, and skips the fitting when the data, settings and forecasting code are unchanged (`--force` redoes it). Run `python -m core.db` after it.
- Memory: the forecasting step uses 3 workers (`FORECAST_WORKERS`). 6 used enough memory to crash Docker Desktop.
- Stress levels and the risk index: `.\.venv\Scripts\python.exe -m core.stress` and `.\.venv\Scripts\python.exe -m core.risk_index` write the two Part 6 reports and their figures in seconds. `python -m core.db` works out and stores both tables itself.
- Changing `core/evaluate.py` or `core/forecast.py` changes the forecast fingerprint, so the next `python -m core.evaluate` refits (about 3 minutes) even if the results come out the same.
- One command for everything (Part 7): `.\.venv\Scripts\python.exe -m scripts.run_pipeline` runs all seven steps and records the run in `pipeline_runs` (15-30 s when the forecasts are unchanged); add `--fresh` to redo everything from `data/raw/`, refit included (about 3 minutes). The single-step commands above still work.
- Satellite updates (Part 7): `.\.venv\Scripts\python.exe -m scripts.update_satellite_data --check` downloads and compares only (about 1.5 minutes); without `--check` it saves newer whole months in `data/raw/satellite_updates/<month>/` and runs the pipeline. Needs, once per computer, `.\.venv\Scripts\earthengine.exe authenticate --auth_mode localhost` (the person signs in) and `EE_PROJECT` in `.env`.

## Open items

| Item | Needed by | Note |
|---|---|---|
| `02_extract_earthengine_30plus.js` is missing | Final report | This script made the v2 data. Its method is now known: Part 7 reproduced the v2 values exactly with pixel sizes of 27,830 m and 5,566 m. Add the file to `earthengine/` if it can be found in Google Drive. |
| `gaul_code` is empty for all 35 districts | Final report | Syed's decision in Part 2: v2 files contain no codes. The loader fills the column if v3 files are used. State this as a limitation. |
| Real boundaries response size | Part 8 | 158 KB was measured on the shapes alone. Confirm the real API response stays under 300 KB. |
| GRACE gap months need supervisor confirmation | Next supervisor meeting | July 2017 to May 2018 comes from a published review, not NASA's GLDAS-2 README. |
| Two area measures remain | Final report | Per-km² figures use the demand script's sphere area (346,509.8 km²); `districts.area_km2` uses PostGIS (346,003.5 km²). Same ranking order for all 35 districts; a test keeps this true. State it in the report. |
| Later tables and rebuilds | Part 8 onward | `python -m scripts.run_pipeline` (or `python -m core.db` for the database alone) rebuilds every table it defines. Each new table must be restored by a rebuild. Part 5's three tables are loaded from the result files in `data/processed/`; Part 6's two tables are worked out during the rebuild. `pipeline_runs` is the one table a rebuild keeps (Part 7). |
| GRACE battery-management months not marked | Final report | The review reports missing months during 2011-2017. They are not marked in the data, so Part 5 could not check their effect. Stated as a limitation in the accuracy report. |
| Evidence test results and the limits of the data | Next supervisor meeting | The over-extraction sentence is not allowed, because whole-year rainfall also matches. The tubewell link almost disappears with latitude held fixed. GRACE's series are only meaningful over about 200,000 km², and the largest district is 44,468 km². Ask how this should shape the report and the dashboard's wording. |
| `trend` labels overstate falling districts | Parts 9-11 | The `trends` table stores the plain Seasonal test: 21 falls, against about 10 after correction. Any screen or PDF showing the labels must carry this caveat. |
| Importing `core.db` takes about 2.3 seconds | Part 8 | `load_database` needs `core.analysis`, which loads SciPy and matplotlib. Part 7 kept the rebuild in `core.db`; if the API's start-up time matters, Part 8 can move that call into the pipeline. |
| ARIMA is the model shown | Parts 6-11 | Decided: approved by the supervisor, Dr Raja Asif (reported by Syed on 14 Nov 2026). Set once as `MODEL_SHOWN` in `core/config.py`; every later part must read the model from there. Prophet and seasonal-naive stay stored for comparison. The approved proposal still names Prophet: say so in the final report. |
| Strict split in the backtest | Final report | Decided (Syed, Part 5): settings are chosen on the cut-offs 2009-05 to 2012-05 only, whose forecasts end in 2017-05; accuracy is reported on the cut-offs 2017-05 to 2021-05 only, whose forecasts start in 2017-06. No month is used for both. `evaluate.check_cutoffs` stops the run if changed cut-offs would break this. |
| The floor in the groundwater values | Part 6, final report | Decided (Syed, 14 Nov 2026): no forecast is capped or changed; a forecast under its district's lowest-ever value is flagged `below_floor` in `forecasts` (19 ARIMA rows in 8 districts, 1.62 mm at most). NASA's documentation states no lower limit for `GWS_tavg` (checked 15 Nov 2026), so what the floor is remains an inference. Part 6: 2,454 of 9,800 real months (25%) are within 0.5 mm of their district's lowest value, and the percentile still gives them every level; they are flagged `on_floor` in `stress_monthly` (Syed's decision, 16 Nov 2026). Still open: it bears on Part 4's slopes and on the depletion score, and Li et al. (2019) could not be read. |
| Forecast caveats on every screen and PDF | Parts 9-11 | Wherever the forecast is shown: error roughly triples after year 1; ARIMA's 80% band held 79% to 89% of real values, which is about right; rows flagged `below_floor` must be marked; the model shown was chosen after the results were seen. Months flagged `on_floor` must be marked too. |
| Forecast stress is almost all Stable | Next supervisor meeting, Part 9 | Part 6: ARIMA stays near each district's usual level and cannot foresee a drought, so 99.8% of forecast months in years 2-5 are Stable; the 80% band crosses into another level in 94% to 98% of them. Ask how the map should show forecast stress (for example the band's worse end as well). |
| Stress colours and colour blindness | Part 9 | The colours in CLAUDE.md failed a colour-blindness check (Severe against Critical). The static maps add lines and the floor triangle; the website must not rely on colour alone either. Changing the colours is Syed's decision. |
| Ties in the risk index | Parts 10-11 | Five groups of districts share a rank (ranks 1, 7, 10, 12 and 21), so the group ranked 10 or better holds 11 districts. Screens and PDFs must show shared ranks. |
| Prophet 1.5.0 and pandas 4 | Whenever packages are upgraded | Prophet 1.5.0 uses a pandas option that pandas 4 removes. Keep pandas at 3.x until Prophet supports 4. `pytest.ini` hides the one deprecation message. |
| Three newer satellite months not saved | Syed's decision, next supervisor meeting | Earth Engine holds whole months to 2026-08. `python -m scripts.update_satellite_data` (without `--check`) saves them and reruns everything: every result changes, and the tests that pin v2 figures (9,800 rows, May 2026 results) must then be reviewed. |
| Earth Engine on another computer | Part 12 | The sign-in key is in this laptop's user folder; a server needs its own sign-in and `EE_PROJECT` in its `.env`. Earth Engine sometimes answers "too many requests" (429) and the library retries; lower `EE_REQUEST_WORKERS` if updates ever fail on it. |

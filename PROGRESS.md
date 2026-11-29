# Progress — FYP-I version

Last updated: 29 November 2026

**Released:** tag `fyp1-release` (28 November 2026). From here on this folder only gets fixes the project owner asks for.

## Roadmap status

| Step | Title | Status |
|---|---|---|
| 0 | Audit, clean-up, Git safety | Done (2 Nov 2026) |
| 1 | Data foundation (35 districts) | Done (2 Nov 2026) |
| 2 | PostgreSQL + PostGIS in Docker | Done (2 Nov 2026) |
| 3 | Demand data | Done (2 Nov 2026) |
| 4 | Trends, rainfall deficit & evidence test | Done (3 Nov 2026) |
| 5 | Forecasting & validation | Done (12 Nov 2026). ARIMA became the model shown (15 Nov 2026); `below_floor` flag added |
| 6 | Stress levels & composite risk index | Done (16 Nov 2026). In this version they stay in the background: reports only, no page |
| 7 | One-command pipeline & updates | Done (20 Nov 2026) |
| FYP-I version | Data to Sep 2026 with GAUL codes; ARIMA and Prophet with two yardsticks; the reliable horizon H; the read-only API for the four pages; the four pages; own Docker database | Done (27 Nov 2026). Pushed to the private GitHub repository after the project owner confirmed the address (`main` only) |
| F4 | Docker and demo scripts: `start_fyp1.bat`, `stop_fyp1.bat`, `docs/demo-guide.md`, cold-start test, tag `fyp1-release` | Done (28 Nov 2026): cold-start test passed, 450 tests pass; tested by the project owner ("It works"); tag `fyp1-release` |
| Fix | Past forecasts taken off the Model comparison page (the project owner's request for the presentation on 30 Nov 2026) | Done (29 Nov 2026): the section, the address `/api/districts/{id}/track-record` and the code and tests only they used removed (deletion table approved); the district list moved into the ARIMA forecast card; demo guide updated (the step removed, `demo-08` deleted, `demo-09` retaken); 448 tests pass; vulture clean. The tag `fyp1-release` stays on the tested release |

## Environment

- Git: one branch, `main`, connected to the private GitHub repository as `origin`.
- Python 3.11.9 in `.venv` (git-ignored): `py -3.11 -m venv .venv`, then
  `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Run Python as `.\.venv\Scripts\python.exe`.
- Website libraries: `npm ci --prefix web` (`scripts/start_demo.py` runs it when they are missing).
- Database: `docker compose up -d --wait` starts the container `gw-fyp1-db` on port 5433, with its data in the
  volume `gw-fyp1_db_data`. The settings and password are in `.env` (git-ignored); on a new computer, copy
  `.env.example` to `.env` and set a password.
- Everything from the raw files: `.\.venv\Scripts\python.exe -m scripts.run_pipeline` (about 30 s when the
  forecasts are unchanged); `--fresh` refits every model too (about 3 minutes).
- Changing `core/evaluate.py` or `core/forecast.py` changes the forecast fingerprint, so the next run refits.
- The dashboard: double-click `start_fyp1.bat` (or `.\.venv\Scripts\python.exe -m scripts.start_demo`): the
  database, the API (port 8001) and the website (port 4174), then the browser. `stop_fyp1.bat` (or `--stop`)
  stops them and removes the database container; its data stay. The demo: `docs/demo-guide.md`.
- Tests: `.\.venv\Scripts\python.exe -m pytest`. The browser tests drive the installed Microsoft Edge.
- Memory: the forecasting step uses 3 workers (`FORECAST_WORKERS`); 6 used enough memory to crash Docker Desktop.
- Satellite updates: `.\.venv\Scripts\python.exe -m scripts.update_satellite_data --check` compares only. Needs,
  once per computer, `.\.venv\Scripts\earthengine.exe authenticate --auth_mode localhost` and `EE_PROJECT` in
  `.env`.

## Open items

| Item | Needed by | Note |
|---|---|---|
| `02_extract_earthengine_30plus.js` is missing | Final report | This script made the v2 data. Part 7 reproduced the v2 values exactly with pixel sizes of 27,830 m and 5,566 m. Add the file to `earthengine/` if it can be found in Google Drive. |
| GRACE gap months need supervisor confirmation | Next supervisor meeting | July 2017 to May 2018 comes from a published review, not NASA's GLDAS-2 README. |
| Two area measures remain | Final report | Per-km² figures use the demand script's sphere area (346,509.8 km²); `districts.area_km2` uses PostGIS (346,003.5 km²). Same ranking order for all 35 districts; a test keeps this true. |
| GRACE battery-management months not marked | Final report | The review reports missing months during 2011-2017. They are not marked in the data. Stated as a limitation in the accuracy report. |
| Evidence test results and the limits of the data | Next supervisor meeting | The over-extraction sentence is not allowed, because whole-year rainfall also matches. The tubewell link almost disappears with latitude held fixed. GRACE's series are only meaningful over about 200,000 km²; the largest district is 44,468 km². |
| `trend` labels overstate falling districts | Final report | The `trends` table stores the plain Seasonal test: 21 falls, against about 10 after correction. The Dataset Explorer shows this caveat beside the labels. |
| The model shown | Final report | ARIMA, by the Part 5 rule between ARIMA and Prophet (7.54 vs 10.74 mm on the choosing cut-offs, 14.23 vs 15.16 mm on the reporting cut-offs; both known before the rule was applied). Five more models were tried and are recorded in `docs/reports/forecast-review.md`. The approved proposal names Prophet: say so in the final report. |
| The normal year is close to ARIMA | Final report, viva | The normal year (a yardstick) scored lower than ARIMA on the choosing cut-offs (7.33 vs 7.54 mm) and slightly higher on the reporting cut-offs (14.35 vs 14.23 mm). On the reporting cut-offs ARIMA has the lowest error in 19 of 35 districts; on the choosing cut-offs the normal year wins 23 (ARIMA 6). The Model Comparison table shows both. |
| The reliable horizon H = 0 | Final report | No block of 3 forecast months passed the rule on both groups of cut-offs (`docs/reports/reliable-horizon.md`): beyond the first months the forecast moves toward a normal year. A test fails if new data change H. |
| Strict split in the backtest | Final report | Settings are chosen on the cut-offs 2009-05 to 2012-05 only; accuracy is reported on the cut-offs 2017-05 to 2021-05 only. `evaluate.check_cutoffs` stops the run if changed cut-offs would break this. |
| Forecasts under the floor | Final report | With data to Sep 2026, ARIMA's forecast is under the district's lowest real value in 156 months in 32 districts, by up to 8.23 mm. All flagged `below_floor`, never changed. NASA states no lower limit for `GWS_tavg`, so what the floor is remains an inference. |
| A6 outcome: the rule stopped | Final report | Four candidates were tested under a rule fixed beforehand; the two groups of cut-offs named different winners, so the rule stopped and ARIMA was kept. A guard test fails if new data change that outcome. |
| Prophet reacts to tiny input changes | Final report | A 13th-decimal input change moved Prophet's backtest forecasts in Gwadar by up to 0.46 mm (ARIMA: under 0.001 mm). One sentence in the limitations. |
| Prophet 1.5.0 and pandas 4 | Whenever packages are upgraded | Prophet 1.5.0 uses a pandas option that pandas 4 removes. Keep pandas at 3.x. `pytest.ini` hides the one deprecation message. |
| Starlette asks for `httpx2` | Whenever packages are upgraded | `httpx` still works; `pytest.ini` hides the one warning. Switching needs the project owner's approval of a new library. |
| `/docs` needs internet | Written in the demo guide | FastAPI's documentation page loads its look from the internet; the API itself works offline. |

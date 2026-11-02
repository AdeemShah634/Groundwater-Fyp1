# Progress

Last updated: 3 November 2026

## Roadmap status

| Part | Title | Status |
|---|---|---|
| 0 | Audit, clean-up, Git safety | Done (2 Nov 2026) |
| 1 | Data foundation (35 districts) | Done (2 Nov 2026) |
| 2 | PostgreSQL + PostGIS in Docker | Done (2 Nov 2026) |
| 3 | Demand data | Done (2 Nov 2026) |
| 4 | Trends, rainfall deficit & evidence test | Done (3 Nov 2026) |
| 5 | Forecasting & validation | **Next** |
| 6 | Stress levels & composite risk index | Not started |
| 7 | One-command pipeline & updates | Not started |
| 8 | FastAPI service | Not started |
| 9 | React + Leaflet stress map | Not started |
| 10 | Graphs & risk ranking | Not started |
| 11 | PDF reports | Not started |
| 12 | Docker packaging, testing, deployment, docs | Not started |

## Environment

- Python 3.11.9 in `.venv` (git-ignored). Run Python as `.\.venv\Scripts\python.exe`. The laptop's default `python` is still 3.13 and is not used for this project.
- Rebuild the environment: `python -m venv .venv`, then `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` (use Python 3.11 for the first command).
- Git branch `main`, connected to the private GitHub repository as `origin`.
- Database: `docker compose up -d --wait` starts it; `.\.venv\Scripts\python.exe -m scripts.prepare_demand_data` remakes the demand file; `.\.venv\Scripts\python.exe -m core.db` rebuilds its tables. The settings and password are in `.env` (git-ignored). On a new computer, copy `.env.example` to `.env` and set a password.

## Open items

| Item | Needed by | Note |
|---|---|---|
| `02_extract_earthengine_30plus.js` is missing | Final report | This script made the v2 data. The Part 1 report records the gap. Add it to `earthengine/` if it can be found in Google Drive. |
| `gaul_code` is empty for all 35 districts | Final report | Syed's decision in Part 2: v2 files contain no codes. The loader fills the column if v3 files are used. State this as a limitation. |
| Real boundaries response size | Part 8 | 158 KB was measured on the shapes alone. Confirm the real API response stays under 300 KB. |
| GRACE gap months need supervisor confirmation | Next supervisor meeting | July 2017 to May 2018 comes from a published review, not NASA's GLDAS-2 README. |
| Two area measures remain | Final report | Per-km² figures use the demand script's sphere area (346,509.8 km²); `districts.area_km2` uses PostGIS (346,003.5 km²). Same ranking order for all 35 districts; a test keeps this true. State it in the report. |
| Later tables and rebuilds | Parts 5-6 | `python -m core.db` rebuilds every table it defines. Each new table must be restored by a rebuild, as `demand`, `trends` and `evidence_tests` now are. |
| GRACE battery-management months not marked | Part 5 | The review reports missing months during 2011-2017. `grace_gap` covers only the gap between missions. |
| Evidence test results and the limits of the data | Next supervisor meeting | The over-extraction sentence is not allowed, because whole-year rainfall also matches. The tubewell link almost disappears with latitude held fixed. GRACE's series are only meaningful over about 200,000 km², and the largest district is 44,468 km². Ask how this should shape the report and the dashboard's wording. |
| `trend` labels overstate falling districts | Parts 9-11 | The `trends` table stores the plain Seasonal test: 21 falls, against about 10 after correction. Any screen or PDF showing the labels must carry this caveat. |
| Rainfall deficit is not stored yet | Part 6 | `analysis.rainfall_deficit_rows` is ready. `risk_index` stores its score. |
| Months flagged `incomplete` | Part 7 | Part 4 uses every non-empty value, which is correct for v2 files. With v3 files the newest month may be `incomplete`, and `rainfall_deficit_rows` stops if the newest window has an empty month. Decide how to handle this. |
| Importing `core.db` takes about 2.3 seconds | Parts 7-8 | `load_database` needs `core.analysis`, which loads SciPy and matplotlib. Part 7's pipeline could take over that call, so the API does not load them when it starts. |
| Rainfall measure is not named in CLAUDE.md | Syed's decision | Syed chose whole-year totals for test 3 in Part 4. CLAUDE.md section 3 still says only "rainfall Sen's slope". |

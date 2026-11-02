# Progress

Last updated: 2 November 2026

## Roadmap status

| Part | Title | Status |
|---|---|---|
| 0 | Audit, clean-up, Git safety | Done (2 Nov 2026) |
| 1 | Data foundation (35 districts) | **Next** |
| 2 | PostgreSQL + PostGIS in Docker | Not started |
| 3 | Demand data | Not started |
| 4 | Trends, rainfall deficit & evidence test | Not started |
| 5 | Forecasting & validation | Not started |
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

## Open items

| Item | Needed by | Note |
|---|---|---|
| `02_extract_earthengine_30plus.js` is missing | Part 1 report | This script made the v2 data. Add it to `earthengine/` if it can be found in Google Drive. |
| Table 8.11 and 8.12 Excel originals are not in the project | Part 3 | CLAUDE.md links to `.xlsx` files; the project holds PDF copies of these tables in `data/raw/pbs_sources/`. |
| Run command in the `prepare_demand_data.py` docstring is out of date | Part 3 | It still shows the old location. Update it when Part 3 first runs the script. |
| `prepare_demand_data.py` does not read Table 8.12 | Part 3 | The `demand` table needs `pct_individually_owned`, so Part 3 must decide how to add it without double-counting tubewells. |
| No automated tests exist yet | Part 1 | `pytest` reports "no tests ran". Tests start with the first code in `core/`. |

# Progress

Last updated: 2 November 2026

## Roadmap status

| Part | Title | Status |
|---|---|---|
| 0 | Audit, clean-up, Git safety | Done (2 Nov 2026) |
| 1 | Data foundation (35 districts) | Done (2 Nov 2026) |
| 2 | PostgreSQL + PostGIS in Docker | Done (2 Nov 2026) |
| 3 | Demand data | **Next** |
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
- Database: `docker compose up -d --wait` starts it; `.\.venv\Scripts\python.exe -m core.db` rebuilds its tables. The settings and password are in `.env` (git-ignored). On a new computer, copy `.env.example` to `.env` and set a password.

## Open items

| Item | Needed by | Note |
|---|---|---|
| `02_extract_earthengine_30plus.js` is missing | Final report | This script made the v2 data. The Part 1 report records the gap. Add it to `earthengine/` if it can be found in Google Drive. |
| `gaul_code` is empty for all 35 districts | Final report | Syed's decision in Part 2: v2 files contain no codes. The loader fills the column if v3 files are used. State this as a limitation. |
| Two area calculations | Part 3 | PostGIS gives 346,003.5 km²; `prepare_demand_data.py` gives 346,509.8 km² (0.08% to 0.20% larger per district). Part 3 must state which one the per-km² figures use. |
| Rebuilding the tables | Part 3 | `python -m core.db` rebuilds every table it defines. Later parts must make sure a rebuild also restores their tables. |
| Real boundaries response size | Part 8 | 158 KB was measured on the shapes alone. Confirm the real API response stays under 300 KB. |
| GRACE gap months need supervisor confirmation | Next supervisor meeting | July 2017 to May 2018 comes from a published review, not NASA's GLDAS-2 README. |
| GRACE battery-management months not marked | Part 5 | The review reports missing months during 2011-2017. `grace_gap` covers only the gap between missions. |
| Table 8.11 and 8.12 Excel originals are not in the project | Part 3 | CLAUDE.md links to `.xlsx` files; the project holds PDF copies of these tables in `data/raw/pbs_sources/`. |
| Run command in the `prepare_demand_data.py` docstring is out of date | Part 3 | It still shows the old location. Update it when Part 3 first runs the script. |
| `prepare_demand_data.py` does not read Table 8.12 | Part 3 | The `demand` table needs `pct_individually_owned`, so Part 3 must decide how to add it without double-counting tubewells. |

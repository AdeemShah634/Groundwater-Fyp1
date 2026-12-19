# Groundwater Sustainability Monitoring & Forecasting System for Balochistan

A web-based system that joins satellite groundwater data, rainfall and water-demand figures into one cleaned,
district-wise dataset for the 35 mapped districts of Balochistan, and forecasts each district's groundwater storage
1 to 5 years ahead. Groundwater (NASA GLDAS-2.2 GRACE-DA) and rainfall (CHIRPS) are monthly values averaged over each
district from February 2003 to September 2026; population and tubewell counts come from the Pakistan Bureau of
Statistics. ARIMA and Prophet forecasts are checked with a rolling-origin backtest against one simple guess
(Seasonal naive: the same month of the year before), and the results are shown in a four-page React dashboard served by
a read-only FastAPI service and a PostgreSQL + PostGIS database. Groundwater values are millimetres of water stored
underground, averaged over a whole district, not the depth to the water table. This repository is the FYP-I version of
a final-year project (BS Information Technology).

## Data sources

| Data | Source |
|---|---|
| Groundwater storage (mm of stored water, monthly) | NASA GLDAS-2.2 CLSM GRACE-DA, via Google Earth Engine |
| Rainfall (mm per month) | CHIRPS pentads, via Google Earth Engine |
| District boundaries (35 of the 42 districts; the 7 newest have no public boundaries yet) | FAO GAUL 2024, level 2 |
| Population 2023 | PBS 7th Population & Housing Census 2023, Table 1 |
| Tubewells 2024 | PBS Agricultural Census 2024, Balochistan Tables 8.11 and 8.12 |

## FYP-I deliverables

1. **Approved proposal, literature review and dataset discovery**: the data sources above, described on the
   dashboard's About page.
2. **Cleaned district-wise GRACE, rainfall and demand dataset**: 284 months × 35 districts. The **Dataset Explorer**
   page shows each district's record, trend and data quality, and offers the cleaned data as CSV downloads.
3. **Validated ARIMA/Prophet forecasting models**: a rolling-origin backtest with a strict split (settings chosen on
   the 2009–2012 cut-offs, accuracy reported only on the 2017–2021 cut-offs), compared with Seasonal naive. The
   **Model Comparison & Validation** page shows the errors, the districts won, ARIMA's 80% band and the reliable
   horizon H: how many months ahead the forecast passes both rules shown on that page.

The dashboard has four pages: Overview, Dataset Explorer, Model Comparison & Validation, and About & data sources.
Screenshots of them are in `docs/screenshots/`.

## How to run (Windows)

Needs Docker Desktop (running), Python 3.11 and Node.js (LTS).

The first time only, in PowerShell in the project folder:

1. Copy `.env.example` to `.env` and replace `CHANGE_ME` (twice) with a long random password.
2. Create the Python environment: `py -3.11 -m venv .venv`, then
   `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`
3. Start the database and fill it from the raw files: `docker compose up -d --wait`, then
   `.\.venv\Scripts\python.exe -m scripts.run_pipeline`

The pipeline also writes its reports and charts (data quality, trends, forecast accuracy and the reliable horizon) to
`local_reports/`. That folder stays on your computer: git ignores it.

After that:

- Double-click **`start_fyp1.bat`** to start the database, the API and the website. The dashboard opens at
  http://localhost:4174, and the API's documentation is at http://127.0.0.1:8001/docs.
- Double-click **`stop_fyp1.bat`** to stop everything. The database keeps its data.

Run the tests with `.\.venv\Scripts\python.exe -m pytest`.

## Folder structure

```
api/                  read-only FastAPI service: the addresses and the shape of every answer
core/                 all calculations in plain Python: cleaning, trends, forecasting, backtest, database access
scripts/              commands: run_pipeline, prepare_demand_data, update_satellite_data, start_dashboard
web/                  React dashboard (Vite, Chart.js)
tests/                pytest tests
earthengine/          Google Earth Engine script that extracts the satellite data
data/raw/             raw satellite, boundary and PBS files with checksums, never edited
data/processed/       cleaned and joined files made by the pipeline
docs/screenshots/     screenshots of the four dashboard pages
local_reports/        reports and charts written by the pipeline (on your computer only, not in git)
docker-compose.yml    the PostgreSQL + PostGIS database
start_fyp1.bat        starts the database, the API and the dashboard
stop_fyp1.bat         stops them
```

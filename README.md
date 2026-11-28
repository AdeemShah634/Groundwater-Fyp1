# Groundwater Sustainability Monitoring & Forecasting System for Balochistan — FYP-I

A final-year project (BS Information Technology). This repository holds the **FYP-I version**: a cleaned,
district-wise dataset of satellite groundwater, rainfall and water demand for the 35 mapped districts of
Balochistan, and validated forecasts of groundwater storage 1 to 5 years ahead, shown in a React dashboard.

## What FYP-I delivers (from the approved proposal)

1. **Approved proposal, literature review and dataset discovery**: the sources below, and the dashboard's
   About page.
2. **Cleaned district-wise GRACE, rainfall and demand dataset**: February 2003 to September 2026, 284 months ×
   35 districts. The dashboard's **Dataset Explorer** shows each district's record, its trend and data quality, and
   offers the cleaned data as CSV downloads.
3. **Validated ARIMA/Prophet forecasting models**: a rolling-origin backtest with a strict split (settings chosen
   on the cut-offs 2009–2012, accuracy reported on the cut-offs 2017–2021 only), against two simple guesses.
   The dashboard's **Model Comparison & Validation** page shows the result.

The dashboard has four pages: Overview, Dataset Explorer, Model Comparison & Validation, and About & data sources.

## FYP-II scope (Jan–Jul 2027)

1. Interactive GIS dashboard with district risk map.
2. Composite risk index and exportable PDF reports.
3. Fully tested, deployed system and final report.

## Data sources

| Data | Source |
|---|---|
| Groundwater storage (mm of stored water) | NASA GLDAS-2.2 CLSM GRACE-DA, via Google Earth Engine |
| Rainfall (mm per month) | CHIRPS pentads, via Google Earth Engine |
| District boundaries (35 districts) | FAO GAUL 2024, level 2 |
| Population 2023 | PBS 7th Population & Housing Census 2023, Table 1 |
| Tubewells 2024 | PBS Agricultural Census 2024, Balochistan Tables 8.11 and 8.12 |

## How it is built

Three tiers: a **React** dashboard (Chart.js graphs) → a read-only **FastAPI** service → **PostgreSQL + PostGIS**
in Docker. All calculations are in plain Python (`core/`) and run once, in one pipeline command; the API and the
dashboard only read the saved results.

## Running it on Windows

Needs Docker Desktop, Python 3.11 and Node.js (LTS). From the project folder, in PowerShell:

1. Copy `.env.example` to `.env` and replace `CHANGE_ME` (twice) with a long random password.
2. Start the database (port 5433): `docker compose up -d --wait`
3. Create the Python environment: `py -3.11 -m venv .venv`, then
   `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`
4. Build the database from the raw files: `.\.venv\Scripts\python.exe -m scripts.run_pipeline`
5. Start the API and the dashboard and open the browser: `.\.venv\Scripts\python.exe -m scripts.start_demo`
   (the dashboard is at http://localhost:4174, the API's documentation at http://127.0.0.1:8001/docs)

After the first time, double-click **`start_fyp1.bat`** to start everything and **`stop_fyp1.bat`** to stop it
(the database's data stays). `docs/demo-guide.md` is a 15-minute walk through the dashboard.

Run the tests with `.\.venv\Scripts\python.exe -m pytest`.

## Reading the results honestly

- Groundwater values are the **amount of water stored underground, in mm**, not the depth to the water table.
- Every value is an **average over a whole district** (satellite cells about 28 km across), not a well measurement.
- Patterns are described as **consistent with** over-extraction, never as caused by it.
- Population and tubewells are single snapshots (2023 and 2024), not yearly series.
- 35 of Balochistan's 42 districts are covered: the 7 newest have no public boundaries yet.
- Forecasts beyond the first months move toward a normal year: wet and dry years cannot be foreseen, so the 80%
  range matters more than the line.

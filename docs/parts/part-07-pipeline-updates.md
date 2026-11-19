# Part 07 — One-command pipeline & updates
Completed: 20 November 2026 · Supervisor meeting: not yet held for Part 7

## Goal

Rebuild the whole system from the raw files with one command, and bring in new satellite months from Google Earth
Engine with another (Objective 2: the map is "updated as new satellite data becomes available"). Every step is timed
and every run is recorded, so the dashboard can show when the data was last updated.

## What was built

| File | Purpose |
|---|---|
| `scripts/run_pipeline.py` | The one command: seven steps in order (clean, demand, trends, forecasts, stress levels, risk index, database), each timed; `--fresh` refits the forecasts; a failed step is recorded as a failed run |
| `scripts/update_satellite_data.py` | Finds the newest month complete in both datasets; downloads a complete new extraction with the method of the v2 files; checks it; compares it with the files in use; saves it in its own folder and runs the pipeline. `--check` saves nothing |
| `core/config.py` | Chooses the satellite files in use (the newest saved update, or the v2 files); `LAST_MONTH` follows them; `env_setting` reads `.env`; Earth Engine and pipeline settings |
| `core/clean.py` | `check_usable` stops on months that are not whole; saved updates keep their own fingerprints; the data quality report names the files used |
| `core/db.py` | `pipeline_runs` run log, kept across rebuilds; `check_connection`; a 5-second limit on every connection attempt |
| `core/analysis.py` | The newest-month limitation line follows the month's quality flag (unchanged for v2 files) |
| `earthengine/extract_balochistan_gee.js` | Now averages at the v2 pixel sizes (27,830 m and 5,566 m) |
| `docs/reports/part-07-satellite-update.md` | The latest update check, written by the update script |
| `tests/test_pipeline.py`, `tests/test_update.py`, `tests/test_config.py` | New tests; more in `test_clean.py`, `test_db.py` and `test_analysis.py` |

## How to run it

```powershell
.\.venv\Scripts\python.exe -m scripts.run_pipeline --fresh           # everything from data/raw/ (about 3 minutes)
.\.venv\Scripts\python.exe -m scripts.run_pipeline                   # skips the refit when nothing changed (seconds)
.\.venv\Scripts\python.exe -m scripts.update_satellite_data --check  # download and compare only (about 1.5 minutes)
.\.venv\Scripts\python.exe -m scripts.update_satellite_data          # save newer whole months, then run the pipeline
```

The update needs, once per computer, a sign-in (`.\.venv\Scripts\earthengine.exe authenticate --auth_mode localhost`)
and the Google Cloud project registered for Earth Engine as `EE_PROJECT` in `.env`. The sign-in key is stored in the
user's own folder, never in the project.

## Results

| Item | Result |
|---|---|
| Fresh run | 191.5 s: clean 0.2 s, demand 1.4 s, trends 3.4 s, forecasts 171.5 s, stress 6.9 s, risk 2.2 s, database 5.8 s |
| Normal run | 15.6 to 29.0 s; the forecasts are kept because their inputs are unchanged |
| Reproducibility | A fresh run gives byte-identical results: combined data, demand file, forecasts, backtest, accuracy, every report and figure. Only the forecast run's time and two report lines (changed on purpose) differ |
| Run log | Every run is recorded: start, finish, newest data month (2026-05), status, and the time of each step |
| Earth Engine now holds | Whole months to 2026-08 (newest daily groundwater image 2026-08-31, newest rainfall pentad 2026-09-26): 3 months newer than the v2 files |
| Live check, final | The download reproduces all 9,800 shared values of groundwater and of rainfall exactly (largest difference 0.000000 mm) and adds 105 new rows. District shapes identical |
| Pixel sizes of the v2 files | Found by the first check: 27,830 m for groundwater and 5,566 m for rainfall reproduce v2 to 6 decimal places in 14 samples; the v3 script's 5,000 m did not (groundwater median difference 0.31 mm, largest 4.29 mm) |
| Effect the 5,000 m setting would have had | Groundwater slopes at most 0.03 mm/year apart (2 of 35 trend labels flip); risk ranks agree at rho 0.997, largest move 4 places |
| Tests | 359 pass |

The project still uses the v2 files: the update was run as a check only (Syed's decision).

## Decisions and why

| Decision | Why |
|---|---|
| An update saves a complete new extraction in `data/raw/satellite_updates/<newest month>/`, with its own fingerprints, and the newest saved one is used | Files already in `data/raw/` never change; months from different extractions are never mixed; old and new can be compared month by month |
| Check only (Syed) | Saving an update changes every result, so it should be a deliberate decision, not a side effect of testing |
| Updates match the v2 pixel sizes (Syed) | An update then only adds months; the history behind the FYP-I results stays exactly the same |
| Whole months only; the pipeline stops on `incomplete`, `missing` or `invalid` values | A part-month of rain would look like a drought. Values are flagged and the run stops; nothing is used or dropped silently |
| `pipeline_runs` survives rebuilds and is written in the load's transaction | It is a record of runs, not data from the raw files, and it must never claim data the tables do not hold |
| Check the database first; limit every connection attempt to 5 seconds | A stopped database is reported in seconds instead of after the forecasts; on Windows a refused connection otherwise waits for ever |
| The demand script runs unchanged, in its own process | CLAUDE.md forbids re-implementing it |
| The files in use are chosen in `config.py` when a program starts; an update runs the pipeline as a new program | Every step's defaults follow the chosen files without changing the steps |

## Tests

359 tests pass; 42 are new. They cover: the steps run in order and are timed; a failed step stops the run and is
recorded with its step and error; a stopped database stops the run before any step; a failure to record never hides
the step's own error; `--fresh` reaches the forecasting step; the run log survives a rebuild and a failed load records
nothing; an unreachable database is reported with what to do. For updates, with a stand-in for Earth Engine: the newest
whole month (including a leap-year February); a year per request; the v3 table format; shapes kept as polygons only;
`--check` saves nothing; a newer month is saved as a new folder whose fingerprints pass, the v2 files stay
byte-identical and the pipeline is started; nothing newer means nothing is downloaded; differences are counted; a month
that is not whole is never saved; a missing project setting says what to do; a saved update is never overwritten; the
`.js` script and `config.py` use the same settings.

## Limitations

- The update was run as a check only; the 3 newer months are not in the project. Saving them will change the trends,
  forecasts, stress levels and risk ranking, and tests that pin v2 results (such as 9,800 rows or May 2026 figures)
  will then need review.
- The pixel sizes of the v2 files were found by reproducing their values; the script that made them,
  `02_extract_earthengine_30plus.js`, is still missing.
- Each update downloads every month again (about 1.5 minutes). Earth Engine sometimes answers "too many requests at
  once"; the library retries by itself.
- When a new month arrives, all forecasts are refitted (about 3 minutes), although the backtest's own months have not
  changed.
- The sign-in belongs to one Google account on one computer. A server (Part 12) needs its own sign-in and `EE_PROJECT`.

## Demo script (5 minutes max)

1. Run `.\.venv\Scripts\python.exe -m scripts.run_pipeline` and point at the seven numbered steps and their times;
   step 4 says the saved forecasts were kept because nothing changed.
2. Explain `--fresh`: the same command redoes everything from the raw files in about 3 minutes, and gives
   byte-identical results.
3. Show the run log: the newest line says success, data to May 2026, and lists each step's time.
4. Open `docs/reports/part-07-satellite-update.md`: Earth Engine has whole months to August 2026, and the download
   matches all 9,800 past values exactly.
5. Tell the pixel-size story in two sentences: the first check differed slightly, the cause was found (v2 used each
   dataset's own pixel size), and the updates now reproduce v2 exactly.
6. Say why the 3 new months were not added yet: it changes every result, so it is a decision for the team and the
   supervisor.

## Connections

| Uses from earlier parts | Provides to later parts |
|---|---|
| Part 1: cleaning, checks and fingerprints | Part 8: `pipeline_runs` for the API's "data last updated", and one command to refresh every table |
| Part 2: the database rebuild in one transaction | Part 9: the newest successful run's `data_last_month` and `finished_at` for the map's label |
| Part 3: the demand script, run unchanged | Part 12: one command for deployment and a scheduled monthly update (optional) |
| Parts 4 to 6: the reports, forecasts, stress levels and risk index as steps | Final report: the v2 method, now known exactly, and the update procedure |

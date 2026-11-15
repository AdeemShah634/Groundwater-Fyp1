# Part 05 — Forecasting & validation
Completed: 12 November 2026 · Revised: 15 November 2026 · Supervisor meeting: decision reported 14 November 2026

**Revision of 15 November 2026.** ARIMA is the model shown, in place of Prophet: approved by the supervisor, Dr Raja Asif (reported by Syed on 14 November 2026). Forecasts are never capped; a forecast under its district's lowest-ever value is flagged `below_floor`. NASA's documentation states no lower limit for `GWS_tavg`. This record describes the system as it is after the revision.

## Goal
Forecast groundwater storage 60 months ahead for each of the 35 districts, and measure how accurate such forecasts have been in the past. This serves Objective 3 and the FYP-I deliverable "validated ARIMA/Prophet forecasting models". Part 6 uses the forecast of the model shown for the stress levels of future months.

## What was built

| File | Purpose |
|---|---|
| `core/forecast.py` (new) | The three models: seasonal ARIMA (the model shown), Prophet and seasonal-naive (comparisons). One district's past values go in, a forecast comes out. Also runs districts in parallel |
| `core/evaluate.py` (new) | The rolling-origin backtest, RMSE, MAE and band coverage, the choice of settings, the `below_floor` flag, the skip-if-unchanged fingerprint, the result files, the accuracy report and its charts |
| `core/clean.py` (changed) | Reads the three result files and the run record back, and checks them before they are stored |
| `core/db.py` (changed) | Adds the `forecasts`, `backtest_results` and `model_accuracy` tables and their read functions. A rebuild loads them from the result files and refuses results that do not belong to the stored data |
| `core/plots.py` (changed) | Adds three charts. The title and axis-label code is shared with the Part 4 chart |
| `core/config.py` (changed) | Adds `MODEL_SHOWN`, the horizon, cut-offs, candidate settings, band width, seed, worker count, model names, colours and new paths |
| `requirements.txt` (changed) | Adds `prophet==1.5.0` and `statsmodels==0.15.0`, both listed in CLAUDE.md section 4 |
| `pytest.ini` (changed) | Hides one known deprecation message that Prophet 1.5.0 triggers under pandas 3.1 |
| `.gitattributes` (changed) | Keeps `data/processed/*.json` byte-identical on every computer |
| `CLAUDE.md` (changed) | Names ARIMA as the model shown, with the approval; records the strict split and the floor rule; lists the new columns |
| `data/processed/forecasts.csv` | 6,300 rows |
| `data/processed/backtest_results.csv` | 56,700 rows |
| `data/processed/model_accuracy.csv` | 1,050 rows |
| `data/processed/forecast_run.json` | The run record: fingerprint, time of the run, chosen settings, every candidate's score |
| `docs/reports/part-05-accuracy.md` | The accuracy report, written by `core/evaluate.py` |
| `docs/figures/part-05-*.png` | Three charts |
| `tests/test_forecast.py` (new) | 32 tests needing no database |
| `tests/test_evaluate.py` (new) | 48 tests needing no database |
| `tests/test_db.py` (changed) | 17 more tests of the stored tables |

### Tables created

| Table | One row per | Rows | Columns |
|---|---|---|---|
| `forecasts` | district × model × future month | 6,300 (35 × 3 × 60) | `district_id`, `model`, `month`, `horizon_month`, `yhat_mm`, `lower_mm`, `upper_mm`, `below_floor`, `trained_until`, `run_at`. Primary key: `district_id`, `month`, `model` |
| `backtest_results` | district × model × cut-off × month | 56,700 (35 × 3 × 9 × 60) | `district_id`, `model`, `origin`, `month`, `horizon_month`, `predicted_mm`, `lower_mm`, `upper_mm`, `actual_mm`. Primary key: `district_id`, `month`, `model`, `origin` |
| `model_accuracy` | district × model × horizon year × kind of cut-off | 1,050 (35 × 3 × 5 × 2) | `district_id`, `model`, `horizon_year`, `rmse_mm`, `mae_mm`, `coverage_pct`, `used_for_tuning`. Primary key: all four of `district_id`, `model`, `horizon_year`, `used_for_tuning` |

- The forecast shown is the rows whose `model` equals `MODEL_SHOWN` in `core/config.py` (`arima`). The other two models' rows are kept for comparison.
- `lower_mm`, `upper_mm` and `coverage_pct` are filled for ARIMA and Prophet. Seasonal-naive has no band.
- `below_floor` is true when `yhat_mm` is any amount under the district's lowest real value. The forecast itself is never changed.

## How to run it
Run from the project root, with Docker Desktop running.
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait
.\.venv\Scripts\python.exe -m core.evaluate
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
```
`python -m core.evaluate` skips the fitting when the data, the settings, the two library versions and the two forecasting source files are unchanged. `--force` redoes it.

## Method

| Step | Cut-offs | Forecast months | Purpose |
|---|---|---|---|
| Tuning | 2009-05, 2010-05, 2011-05, 2012-05 | 2009-06 to 2017-05 | Choose one setting per model |
| Reporting | 2017-05, 2018-05, 2019-05, 2020-05, 2021-05 | 2017-06 to 2026-05 | Report accuracy |
| Final forecast | 2026-05 | 2026-06 to 2031-05 | The forecast that is stored and shown |

- At each cut-off a model receives only the months up to it, then forecasts the next 60.
- No month is used both for tuning and for reporting. `evaluate.check_cutoffs` stops the run if the cut-offs are ever changed so that they overlap.
- A candidate's score is its RMSE in each district over all tuning forecasts, averaged over the districts. One setting per model is used for all districts.
- ARIMA: statsmodels' `ARIMA` class, four candidate orders, one for each long-run behaviour. Its 80% band is the library's prediction interval.
- Prophet: linear trend, yearly seasonality only, 80% interval, `changepoint_prior_scale` from 0.001, 0.01, 0.05, 0.5.
- Seasonal-naive: each month repeats the same month of the last year before the cut-off.

## Results

| Item | Result |
|---|---|
| Model shown | ARIMA `(1,0,0)(0,1,1,12)` |
| Chosen settings and their scores | ARIMA `(1,0,0)(0,1,1,12)` 7.54 mm; Prophet `changepoint_prior_scale=0.01` 10.74 mm; seasonal-naive 9.11 mm |
| Forecast months compared per model | 10,500 (35 districts × 5 cut-offs × 60 months) |
| Middle district's RMSE, year 1 | ARIMA 5.3 mm, Prophet 5.9 mm, seasonal-naive 7.6 mm |
| Middle district's RMSE, year 5 | ARIMA 15.5 mm, Prophet 16.9 mm, seasonal-naive 16.9 mm |
| Middle district's RMSE, all 60 months | ARIMA 14.5 mm, Prophet 15.3 mm, seasonal-naive 15.4 mm |
| Middle district's MAE, all 60 months | ARIMA 8.1 mm, Prophet 9.1 mm, seasonal-naive 8.7 mm |
| Lowest RMSE over all 60 months, reporting cut-offs | ARIMA 28 districts, Prophet 6, seasonal-naive 1 |
| Lowest RMSE over all 60 months, choosing cut-offs | ARIMA 28 districts, Prophet 0, seasonal-naive 7 |
| ARIMA's 80% band, real values inside | Years 1 to 5: 88.6%, 82.1%, 82.2%, 78.8%, 80.3%. About right |
| Prophet's 80% band, real values inside | Years 1 to 5: 85.0%, 75.3%, 74.7%, 70.2%, 69.3%. Too narrow in years 3 to 5 |
| Band width in the new forecast | ARIMA 25.2 mm in year 1, 28.8 mm in year 5. Prophet 25.3 and 25.6 mm |
| Values on the floor | 2,454 of 9,800 lie within 0.5 mm of their district's lowest value |
| New forecast months flagged `below_floor` | ARIMA 19 of 2,100 (8 districts, 1.62 mm at most); Prophet 258 (12 districts); seasonal-naive 0 |
| Backtest forecast months under the district's lowest value | ARIMA 2.0%; Prophet 45.9%; seasonal-naive 0% |
| Without the GRACE gap months, RMSE all 60 months | ARIMA 14.74, Prophet 15.50, seasonal-naive 15.71 (with them: 14.48, 15.28, 15.43) |
| Marked fits among the stored results | 0 of 350 for ARIMA, 0 of 350 for Prophet |
| Run time, 3 workers | 190 to 318 seconds, depending on what else the laptop is doing |
| Second run with nothing changed | Skips the fitting; report and charts byte-identical |

**Reading of the results.** ARIMA, the model shown, has the lowest error in 28 of 35 districts, on the reporting cut-offs and on the choosing cut-offs alike. Its error nearly triples from year 1 to year 2 and then stays near 15 to 16 mm, so later years are rough guides. Over all 60 months it is only a little better than repeating last year (14.5 against 15.4 mm). Its 80% band holds about the share of real values it promises.

## Decisions and why

| Decision | Made by | Reason | Alternative considered |
|---|---|---|---|
| ARIMA is the model shown, in place of Prophet | Approved by the supervisor, Dr Raja Asif; reported by Syed on 14 November 2026 | ARIMA had the lowest error of the three models in 28 of 35 districts (lower than Prophet's in 29), and Prophet's forecast went under the floor far more often | Keep Prophet, as the approved proposal says |
| Strict split: tuning forecasts end 2017-05, reporting forecasts start 2017-06 | Syed, on Claude's recommendation, before any result | CLAUDE.md section 12 forbids tuning on data used to report accuracy. Only this split has no shared month | Tuning cut-offs 2013 to 2016, with longer histories but four shared years |
| Candidate settings and the choosing rule fixed before any accuracy was seen | Claude | No choice of setting can then be coloured by the results | Tune after looking |
| Report that the model shown was chosen after the reporting results were seen, and show the choosing cut-offs | Syed | The reported accuracy is that of the winner. The choosing cut-offs agree with it | Say nothing |
| No forecast is capped; forecasts under the lowest-ever value are flagged `below_floor` | Syed, 14 November 2026 | The method must not be bent to hide a weakness. The flag lets the map and reports mark such months | Hold forecasts at each district's lowest value |
| `below_floor` means any amount under the lowest-ever value | Syed | Simple and literal | Only more than 0.5 mm under |
| One setting per model for all districts | Claude | Four cut-offs are too few to choose a setting per district without overfitting | A setting per district |
| Fit ARIMA with statsmodels' `ARIMA` class, not `SARIMAX` | Claude, on fit health alone | With `SARIMAX`, 31 of 350 fits of one candidate broke down or stopped early. With `ARIMA`, none of 350 did | Keep `SARIMAX` and rescue failed fits |
| A fit that breaks down is refitted from a vague starting state and marked; an early-stopped fit is kept and marked | Claude | A run must not stop on one fit, and dropping fits would flatter the model | Drop failed fits |
| A band is called too narrow only when it falls more than 5 points short of 80% | Claude | The reported forecasts overlap, so a smaller shortfall is within chance. Applied to both models alike | Call any shortfall too narrow |
| Keep all three models' forecasts, backtest results and accuracy | Syed | The comparison must stay checkable | Store the model shown only |
| `used_for_tuning` is part of `model_accuracy`'s key | Claude | Accuracy on tuning cut-offs is kept, but apart, so it can never be mistaken for the reported accuracy | Store reported accuracy only |
| Result files in `data/processed/`, loaded by `python -m core.db` | Claude | Fitting takes minutes, and a database rebuild must restore every table in seconds | Refit inside the database load |
| Fingerprint covers data, settings, library versions and the two source files | Claude | Stored results then always match the code that is committed. A test fails if they do not | Skip on unchanged data only |
| 3 parallel workers | Syed asked for low memory use | 6 workers used enough memory to crash Docker Desktop | 6 workers |
| Example district Quetta, named before any result | Claude | It cannot then be picked for how it looks | The best-fitting district |

## Tests
261 tests pass: 164 from Parts 0 to 4 and 97 from Part 5.

| Check | Result |
|---|---|
| RMSE, MAE and coverage against a hand calculation | Match |
| Stored accuracy for Quetta, year 3, recalculated with plain Python from the backtest file | Match for all three models, including ARIMA's coverage |
| Stored seasonal-naive forecasts recalculated from the combined file | Match for all 18,900 rows |
| Stored real values against the combined file | Match for all 56,700 rows |
| `below_floor` flags recalculated with plain Python from the combined file | Match for all 6,300 rows |
| `below_floor` flags recalculated by the database from its own tables | 0 disagreements |
| A forecast under the floor is flagged and left exactly as the model gave it | Proven |
| A model is given only the months up to its cut-off | Proven with a spy model |
| Changing months after a cut-off cannot change its forecast | Proven |
| Changing the reporting months cannot change the chosen settings | Proven |
| Cut-offs that would overlap stop the run | Proven |
| Stored tables against the CSV text, read with Python's `csv` reader | Exactly identical for all three tables |
| Results that do not belong to the stored data are refused, and the old data is kept | Proven for three kinds of mismatch |
| Saved fingerprint equals the current data, settings and code | Match |
| Saved report equals what the saved results produce | Match |
| Deliberate mistakes planted in a temporary copy (12 November) | 10 of 10 caught |

Dead-code check (15 November 2026):

| Check | Result |
|---|---|
| 1. `vulture core scripts tests --min-confidence 80` | Nothing found |
| 2. Unused imports, commented-out code, debug prints, TODOs | None in Part 5 files |
| 3. Unused files | None. Every file is code, a test, a result, a chart or a document |
| 4. Unused dependencies | None. `prophet` and `statsmodels` are imported in `core/forecast.py` |
| 5. Duplicated logic | The model shown is named only in `core/config.py`; the floor rule exists once in `core/evaluate.py`; SQL is only in `core/db.py` |
| 6. Obsolete references | None. No file says Prophet is the main model, except the approved proposal and the history in `docs/PROCESS.md` |

## Limitations
- **The model shown was chosen with the reporting results in view.** ARIMA's reported accuracy is that of the winner. The choosing cut-offs point the same way, but each model's setting was tuned on them.
- **The approved proposal names Prophet as the main model.** The change to ARIMA is recorded here and in CLAUDE.md, and must be explained in the final report.
- **ARIMA is only a little better than repeating last year** over all 60 months, and its error roughly triples after year 1.
- **The floor.** The data has a lowest level per district. NASA's documentation states no lower limit for `GWS_tavg`, so what the floor is remains an inference. Flagged forecasts have no counterpart in the data.
- **Five reporting cut-offs, all in May, with overlapping forecasts.** They are not independent tests.
- **Districts are not independent** (Part 4), so 35 districts overstate the amount of separate evidence.
- **Settings were chosen on histories of 6 to 9 years** and are used on histories of 14 to 23 years.
- **The groundwater model has no pumping in it** (Part 4, and NASA's own list of limitations). A forecast continues past behaviour only.
- **GRACE months missing during 2011-2017** are not marked in the data, so their effect cannot be checked.
- **Li and others (2019)**, the paper NASA cites for this product, could not be read.
- **Prophet 1.5.0 uses a pandas option that pandas 4 will remove.** pandas must stay at 3.x until Prophet supports 4.
- **Results are repeatable on this laptop.** Another processor may give tiny differences in the fits.

## Demo script (5 minutes max)
1. Open `docs/reports/part-05-accuracy.md` and read the Summary aloud (1 minute).
2. Show the table "How the test was done" and say: "nothing used for choosing a setting was used for marking" (1 minute).
3. Show the section "The choice of the model shown": ARIMA won on both groups of cut-offs, and the supervisor approved it (1 minute).
4. Show `docs/figures/part-05-example-forecast.png`: Quetta's real values, ARIMA's test forecast and its new forecast with the band, and the floor (1 minute).
5. Run `.\.venv\Scripts\python.exe -m core.evaluate` to show it skips unchanged work, then `.\.venv\Scripts\python.exe -m pytest -q` to show 261 tests passing (1 minute).

## Connections
- **Uses from earlier parts:** `combined_monthly.csv` and its checks (Part 1), the database and its all-or-nothing load (Part 2), `monthly_matrix` and the chart style (Part 4).
- **Provides to later parts:** `config.MODEL_SHOWN`, and that model's forecast, band and `below_floor` flag for stress levels of future months (Part 6); the three tables for the API (Part 8) and graphs (Part 10); `run_forecasting` and its skip rule for the one-command pipeline (Part 7); accuracy figures and caveats for the PDF reports (Part 11).

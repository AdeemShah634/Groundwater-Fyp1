# Part 05 — Forecasting & validation
Completed: 12 November 2026 · Supervisor meeting: not yet recorded

## Goal
Forecast groundwater storage 60 months ahead for each of the 35 districts, and measure how accurate such forecasts have been in the past. This serves Objective 3 and the FYP-I deliverable "validated ARIMA/Prophet forecasting models". Part 6 uses Prophet's forecast for the stress levels of future months.

## What was built

| File | Purpose |
|---|---|
| `core/forecast.py` (new) | The three models: Prophet (main), seasonal ARIMA and seasonal-naive (comparisons). One district's past values go in, a forecast comes out. Also runs districts in parallel |
| `core/evaluate.py` (new) | The rolling-origin backtest, RMSE, MAE and band coverage, the choice of settings, the skip-if-unchanged fingerprint, the result files, the accuracy report and its charts |
| `core/clean.py` (changed) | Reads the three result files and the run record back, and checks them before they are stored |
| `core/db.py` (changed) | Adds the `forecasts`, `backtest_results` and `model_accuracy` tables and their read functions. A rebuild loads them from the result files and refuses results made from older data |
| `core/plots.py` (changed) | Adds three charts. The title and axis-label code is now shared with the Part 4 chart |
| `core/config.py` (changed) | Adds the horizon, cut-offs, candidate settings, band width, seed, worker count, model names, colours and new paths |
| `requirements.txt` (changed) | Adds `prophet==1.5.0` and `statsmodels==0.15.0`, both listed in CLAUDE.md section 4 |
| `pytest.ini` (changed) | Hides one known deprecation message that Prophet 1.5.0 triggers under pandas 3.1 |
| `.gitattributes` (changed) | Keeps `data/processed/*.json` byte-identical on every computer |
| `data/processed/forecasts.csv` | 6,300 rows, 398 KB |
| `data/processed/backtest_results.csv` | 56,700 rows, 4.6 MB |
| `data/processed/model_accuracy.csv` | 1,050 rows, 65 KB |
| `data/processed/forecast_run.json` | The run record: fingerprint, time of the run, chosen settings, every candidate's score |
| `docs/reports/part-05-accuracy.md` | The accuracy report, written by `core/evaluate.py` |
| `docs/figures/part-05-*.png` | Three charts, 292 KB in total |
| `tests/test_forecast.py` (new) | 30 tests needing no database |
| `tests/test_evaluate.py` (new) | 44 tests needing no database |
| `tests/test_db.py` (changed) | 14 more tests of the stored tables |

### Tables created

| Table | One row per | Rows | Columns |
|---|---|---|---|
| `forecasts` | district × model × future month | 6,300 (35 × 3 × 60) | `district_id`, `model`, `month`, `horizon_month`, `yhat_mm`, `lower_mm`, `upper_mm`, `trained_until`, `run_at`. Primary key: `district_id`, `month`, `model` |
| `backtest_results` | district × model × cut-off × month | 56,700 (35 × 3 × 9 × 60) | `district_id`, `model`, `origin`, `month`, `horizon_month`, `predicted_mm`, `lower_mm`, `upper_mm`, `actual_mm`. Primary key: `district_id`, `month`, `model`, `origin` |
| `model_accuracy` | district × model × horizon year × kind of cut-off | 1,050 (35 × 3 × 5 × 2) | `district_id`, `model`, `horizon_year`, `rmse_mm`, `mae_mm`, `coverage_pct`, `used_for_tuning`. Primary key: all four of `district_id`, `model`, `horizon_year`, `used_for_tuning` |

`lower_mm`, `upper_mm` and `coverage_pct` are filled for Prophet only. `backtest_results` has two columns beyond CLAUDE.md section 10 (`lower_mm`, `upper_mm`), so that the coverage in `model_accuracy` can be checked from stored rows.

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
- Prophet: linear trend, yearly seasonality only, 80% interval, `changepoint_prior_scale` from 0.001, 0.01, 0.05, 0.5.
- ARIMA: statsmodels' `ARIMA` class, with four candidate orders, one for each long-run behaviour.
- Seasonal-naive: each month repeats the same month of the last year before the cut-off.

## Results

| Item | Result |
|---|---|
| Chosen settings | Prophet `changepoint_prior_scale=0.01` (score 10.74 mm); ARIMA `(1,0,0)(0,1,1,12)` (score 7.54 mm); seasonal-naive scores 9.11 mm |
| Forecast months compared per model | 10,500 (35 districts × 5 cut-offs × 60 months) |
| Middle district's RMSE, year 1 | Prophet 5.9 mm, ARIMA 5.3 mm, seasonal-naive 7.6 mm |
| Middle district's RMSE, year 5 | Prophet 16.9 mm, ARIMA 15.5 mm, seasonal-naive 16.9 mm |
| Middle district's RMSE, all 60 months | Prophet 15.3 mm, ARIMA 14.5 mm, seasonal-naive 15.4 mm |
| Middle district's MAE, all 60 months | Prophet 9.1 mm, ARIMA 8.1 mm, seasonal-naive 8.7 mm |
| Districts where each model has the lowest RMSE, all 60 months | Prophet 6, ARIMA 28, seasonal-naive 1 |
| Districts where each model has the lowest RMSE, year 1 | Prophet 15, ARIMA 20, seasonal-naive 0 |
| Prophet's 80% band, real values inside | Year 1: 85.0%. Year 2: 75.3%. Year 3: 74.7%. Year 4: 70.2%. Year 5: 69.3% |
| Prophet's band width in the new forecast | 25.3 mm in year 1, 25.6 mm in year 5 |
| Values on the floor | 2,454 of 9,800 lie within 0.5 mm of their district's lowest value |
| New forecast months below the district's lowest value | Prophet 234 of 2,100 (11 districts); ARIMA 7 (2 districts); seasonal-naive 0 |
| Backtest forecast months below the district's lowest value | Prophet 41.2%; ARIMA 1.4%; seasonal-naive 0% |
| Without the GRACE gap months, RMSE all 60 months | Prophet 15.50, ARIMA 14.74, seasonal-naive 15.71 (with them: 15.28, 14.48, 15.43) |
| Marked fits among the stored results | 0 of 350 for Prophet, 0 of 350 for ARIMA |
| Run time, 3 workers | 190 seconds: tuning 130, reporting 50, final forecast 7 |
| Database rebuild | 6.6 seconds |
| Second run with nothing changed | Skips the fitting; report and charts byte-identical |
| Part 4 report and charts after the chart-code change | Byte-identical |

**Reading of the results.** Prophet is not the most accurate model in this test: ARIMA has the lowest error in 28 of 35 districts. Prophet beats seasonal-naive in year 1 only, and over all 60 months the two are level. Error nearly triples from year 1 to year 2 and then stays near 16 to 17 mm. Prophet's band is too narrow from year 2 on and does not widen. Prophet remains the forecast that is shown, as the approved proposal specifies.

## Decisions and why

| Decision | Made by | Reason | Alternative considered |
|---|---|---|---|
| Strict split: tuning forecasts end 2017-05, reporting forecasts start 2017-06 | Syed, on Claude's recommendation, before any result | CLAUDE.md section 12 forbids tuning on data used to report accuracy. Only this split has no shared month | Tuning cut-offs 2013 to 2016, with longer histories but four shared years |
| Candidate settings and the choosing rule fixed before any accuracy was seen | Claude | No choice can then be coloured by the results | Tune after looking |
| One setting per model for all districts | Claude | Four cut-offs are too few to choose a setting per district without overfitting | A setting per district |
| ARIMA settings chosen the same way as Prophet's | Claude | A fair comparison needs both models tuned by one rule. AIC cannot compare models with different differencing | Choose the order by AIC in each fit |
| Fit ARIMA with statsmodels' `ARIMA` class, not `SARIMAX` | Claude, on fit health alone | With `SARIMAX`, 31 of 350 fits of the candidate with a constant broke down or stopped early. With `ARIMA`, none of 350 did, and fitting was 15 times faster. Decided before any accuracy was seen | Keep `SARIMAX` and rescue failed fits |
| A fit that breaks down is refitted from a vague starting state and marked; an early-stopped fit is kept and marked | Claude | A run must not stop on one fit, and dropping fits would flatter the model | Drop failed fits |
| Forecasts are not clipped at the floor | Claude | The method was fixed before the floor was found. Changing it afterwards needs Syed's and the supervisor's decision | Hold forecasts at each district's lowest value |
| Store all three models' forecasts; band and coverage for Prophet only | Claude | CLAUDE.md section 10 keys `forecasts` by model, and section 3 asks only for Prophet's band coverage | Store Prophet only |
| `used_for_tuning` is part of `model_accuracy`'s key | Claude | Accuracy on tuning cut-offs is kept, but apart, so it can never be mistaken for the reported accuracy | Store reported accuracy only |
| Result files in `data/processed/`, loaded by `python -m core.db` | Claude | Fitting takes minutes, and a database rebuild must restore every table in seconds | Refit inside the database load |
| Fingerprint covers data, settings, library versions and the two source files | Claude | Stored results then always match the code that is committed. A test fails if they do not | Skip on unchanged data only |
| 3 parallel workers | Syed asked for low memory use | 6 workers used enough memory to crash Docker Desktop | 6 workers |
| Example district Quetta, named before any result | Claude | It cannot then be picked for how it looks | The best-fitting district |

## Tests
252 tests pass: 164 from Parts 0 to 4 and 88 new.

| Check | Result |
|---|---|
| RMSE, MAE and coverage against a hand calculation | Match |
| Stored accuracy for Quetta, year 3, recalculated with plain Python from the backtest file | Match for all three models |
| Stored seasonal-naive forecasts recalculated from the combined file | Match for all 18,900 rows |
| Stored real values against the combined file | Match for all 56,700 rows |
| A model is given only the months up to its cut-off | Proven with a spy model |
| Changing months after a cut-off cannot change its forecast | Proven |
| Changing the reporting months cannot change the chosen settings | Proven |
| Cut-offs that would overlap stop the run | Proven |
| Stored tables against the CSV text, read with Python's `csv` reader | Exactly identical for all three tables |
| Results made from older data are refused by the database, and the old data is kept | Proven for two kinds of staleness |
| Saved fingerprint equals the current data, settings and code | Match |
| Saved report equals what the saved results produce | Match |
| Deliberate mistakes planted in a temporary copy | See `docs/PROCESS.md` |

Dead-code check:

| Check | Result |
|---|---|
| 1. `vulture core scripts tests --min-confidence 80` | Nothing found |
| 2. Unused imports, commented-out code, debug prints, TODOs | None in Part 5 files |
| 3. Unused files | None. Every new file is code, a test, a result, a chart or a document |
| 4. Unused dependencies | None. `prophet` and `statsmodels` are imported in `core/forecast.py` |
| 5. Duplicated logic | Column lists are only in `core/clean.py`; the month conversion and the horizon-year rule each exist once; SQL is only in `core/db.py` |
| 6. Obsolete references | None |

## Limitations
- **Prophet is not the most accurate model here**, and its band is too narrow after year 1. Any screen or PDF showing the forecast must say so.
- **The floor.** The data has a lowest level per district that looks like a lower limit of NASA's model. This is an inference from the values and is not confirmed in NASA's documentation. Prophet forecasts below it in 11 districts. Whether to hold forecasts at the floor is undecided.
- **Five reporting cut-offs, all in May, with overlapping forecasts.** They are not independent tests.
- **Districts are not independent** (Part 4), so 35 districts overstate the amount of separate evidence.
- **Settings were chosen on histories of 6 to 9 years** and are used on histories of 14 to 23 years.
- **The groundwater model has no pumping in it** (Part 4). A forecast continues past behaviour only.
- **GRACE months missing during 2011-2017** are not marked in the data, so their effect cannot be checked.
- **Prophet 1.5.0 uses a pandas option that pandas 4 will remove.** pandas must stay at 3.x until Prophet supports 4.
- **Results are repeatable on this laptop.** Another processor may give tiny differences in Prophet's fits.

## Demo script (5 minutes max)
1. Open `docs/reports/part-05-accuracy.md` and read the Summary aloud (1 minute).
2. Show the table "How the test was done" and say: "nothing used for choosing was used for marking" (1 minute).
3. Show `docs/figures/part-05-error-by-horizon-year.png`: error is small in year 1 and about three times larger after it (1 minute).
4. Show `docs/figures/part-05-example-forecast.png`: Quetta's real values, the test forecast and the new forecast, and the floor (1 minute).
5. Run `.\.venv\Scripts\python.exe -m core.evaluate` to show it skips unchanged work, then `.\.venv\Scripts\python.exe -m pytest -q` to show 252 tests passing (1 minute).

## Connections
- **Uses from earlier parts:** `combined_monthly.csv` and its checks (Part 1), the database and its all-or-nothing load (Part 2), `monthly_matrix` and the chart style (Part 4).
- **Provides to later parts:** Prophet's forecast and band for stress levels of future months (Part 6); the three tables for the API (Part 8) and graphs (Part 10); `run_forecasting` and its skip rule for the one-command pipeline (Part 7); accuracy figures and caveats for the PDF reports (Part 11).

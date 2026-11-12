# Part 05 — explained simply

## The idea in one paragraph (with an everyday analogy)

Part 5 teaches the system to look ahead, and then checks how far that look-ahead can be trusted. Think of a weather forecaster who is new in town. Before you believe next week's forecast, you ask: "How good were your forecasts last year?" So we make the forecaster sit a practice exam. We hide the last few years of data, ask for a forecast from an earlier date, and then compare the forecast with what really happened. Only after that exam do we let the forecaster predict the real future, June 2026 to May 2031. The exam result is the important part: it tells the user how much to trust each year of the forecast.

## New words (word → plain meaning)

| Word | Plain meaning |
|---|---|
| Forecast | A prediction of future values, made from the pattern in past values |
| Prophet | The main forecasting method. It fits a trend line plus a pattern that repeats every year |
| ARIMA | A comparison method. It predicts each month from the months just before it |
| Seasonal-naive | The simplest method: "same as the same month last year" |
| Baseline | A very simple method that a clever method must beat to be worth using |
| Cut-off | A past month that we pretend is "today". The model sees nothing after it |
| Backtest | Forecasting from past cut-offs and comparing with what really happened |
| Horizon year | How far ahead a forecast looks. Year 1 is the first 12 months, year 5 is months 49 to 60 |
| RMSE | The typical size of a miss, in mm. Big misses count extra. Smaller is better |
| MAE | The plain average miss, in mm. Smaller is better |
| 80% band | The range Prophet gives around its forecast. The real value should fall inside it 8 times in 10 |
| Coverage | How often the real value really did fall inside the band |
| Setting | A dial that changes how a model behaves. It must be chosen by trying values out |
| Data leakage | Letting a model, or the person tuning it, see the answers before the exam. It makes results look better than they are |
| Fingerprint | A short code worked out from files. If the files change, the code changes |
| Floor | The lowest level a district's groundwater value returns to and cannot go below |

## Walk through the code (each file: purpose, then its key lines explained)

### `core/config.py` — the rules of the exam

```python
TUNING_ORIGINS = ("2009-05", "2010-05", "2011-05", "2012-05")
REPORTING_ORIGINS = ("2017-05", "2018-05", "2019-05", "2020-05", "2021-05")
```
These are the cut-offs. The first group is used only to choose the settings. The second group is used only to report accuracy. Forecasts from the first group end in May 2017. Forecasts from the second group start in June 2017. So no month is in both.

```python
PROPHET_CHANGEPOINT_PRIOR_SCALES = (0.001, 0.01, 0.05, 0.5)
```
These are the four values tried for Prophet's dial. A small value gives a stiff trend line. A large value lets the line bend a lot. The list was fixed before any result was seen.

### `core/forecast.py` — the three forecasting methods

```python
last_year = history.to_numpy()[-config.MONTHS_PER_YEAR:]
return forecast_table(np.resize(last_year, horizon))
```
This is the whole seasonal-naive method. It takes the last 12 values and repeats them, month for month.

```python
model = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False,
                interval_width=config.PROPHET_INTERVAL_WIDTH, changepoint_prior_scale=changepoint_prior_scale)
```
This sets Prophet up as CLAUDE.md asks: a yearly pattern only, and an 80% band.

```python
np.random.seed(config.FORECAST_RANDOM_SEED)
```
Prophet builds its band from random samples. This line fixes the "dice", so every rerun gives exactly the same band.

```python
model = ARIMA(history.to_numpy(), order=order, seasonal_order=seasonal_order, trend=constant)
```
This sets up the ARIMA comparison model with one of the four candidate shapes.

### `core/evaluate.py` — the exam

```python
history = values.loc[:origin]
```
This is the most important line in Part 5. `origin` is the cut-off. The model is handed only the months up to it. This one line is what makes the exam fair.

```python
if max(tuning) + horizon > min(reporting):
```
This check stops the run if anyone ever changes the cut-offs so that the two groups overlap.

```python
error = rows["predicted_mm"] - rows["actual_mm"]
```
A miss is the forecast minus what really happened. RMSE and MAE are both built from these misses.

```python
table["chosen"] = table.index.isin(table.groupby("model", sort=False)["mean_rmse_mm"].idxmin())
```
For each model, the setting with the lowest average error on the first group of cut-offs is chosen.

### `core/clean.py` and `core/db.py` — storing the results

`core/clean.py` reads the three result files back and checks them. `core/db.py` has three new tables: `forecasts`, `backtest_results` and `model_accuracy`. The database refuses forecast results that were made from older data than the data it holds.

### `core/plots.py` — three charts

It draws the error by horizon year, the band's coverage, and one example district (Quetta).

## What happens when you run it (step by step)

Command: `.\.venv\Scripts\python.exe -m core.evaluate`

1. It reads the cleaned monthly groundwater values (35 districts, 280 months).
2. It checks the cut-offs do not break the no-leakage rule.
3. It works out a fingerprint of the data, the settings and the forecasting code. If nothing changed since last time, it skips the slow part.
4. **Choosing settings.** From each of the 4 early cut-offs, every candidate setting forecasts 60 months. The best setting per model is chosen.
5. **Measuring accuracy.** From each of the 5 later cut-offs, the chosen settings forecast 60 months. These are compared with what really happened.
6. **Final forecast.** Each model is trained on all 280 months and forecasts June 2026 to May 2031.
7. It saves three result files and a small record of the run in `data/processed/`.
8. It writes the accuracy report and three charts.

Then `.\.venv\Scripts\python.exe -m core.db` stores the results in the database.

## Try it yourself (safe experiments + how to undo them)

1. **See the skip working.** Run `.\.venv\Scripts\python.exe -m core.evaluate` again. It prints "Data, settings and code are unchanged, so the saved results were kept" and finishes in seconds. Then run `git status`: nothing has changed. Nothing to undo.
2. **Read a forecast from the database.** Run:
   `docker compose exec db psql -U groundwater -d groundwater -c "SELECT month, round(yhat_mm::numeric, 1) AS forecast, round(lower_mm::numeric, 1) AS low, round(upper_mm::numeric, 1) AS high FROM forecasts WHERE district_id = 28 AND model = 'prophet' ORDER BY month LIMIT 12;"`
   This shows Quetta's first forecast year with its band. It only reads, so there is nothing to undo.
3. **Run only the exam-fairness tests.** Run `.\.venv\Scripts\python.exe -m pytest tests/test_evaluate.py -q -k "cutoff"`. These are the tests that guard the no-leakage rule. Nothing to undo.

## Questions my supervisor might ask (with short answers I can say in my own words)

**What is a backtest?**
I pretend it is an earlier date, forecast the next five years using only the data up to that date, and compare with what really happened. I did this from five dates, May 2017 to May 2021, for all 35 districts.

**How did you avoid data leakage?**
The settings were chosen using cut-offs from 2009 to 2012. Their forecasts end in May 2017. Accuracy was reported using cut-offs from 2017 to 2021. Their forecasts start in June 2017. No month is in both groups, and a test in the code stops the run if that is ever broken.

**How accurate is the forecast?**
In the first year, Prophet's typical miss in the middle district is about 6 mm. From the second year on it is about 16 to 17 mm. A district's values usually move within a range of about 90 mm, so the first year is useful and later years are rough.

**Is Prophet the best model?**
No. In my test ARIMA had the lowest error in 28 of 35 districts, and Prophet in 6. Prophet is still the forecast shown, because the approved proposal names it as the main model. I report the result openly, and the report says so wherever the forecast is shown.

**Does Prophet at least beat the simple baseline?**
Only in the first year: 5.9 mm against 7.6 mm. Over all five years Prophet (15.3 mm) and seasonal-naive (15.4 mm) are about the same.

**Can I trust the 80% band?**
In year 1 the real value was inside the band 85% of the time, which is good. By year 5 it was 69%. So the band is too narrow for later years. The band also stays about 25 mm wide in every year, although the errors nearly triple, so it does not show how uncertainty grows.

**What is the "floor" you found?**
Each district's value has a lowest level it returns to and stays on. About a quarter of all values sit on it. I think it is a lower limit of NASA's model, but I have not confirmed that in NASA's documents. Prophet sometimes forecasts below it, which the data itself never shows. I counted those cases and reported them. I did not change the forecasts.

**Why forecast five years if later years are so uncertain?**
The proposal asks for 1 to 5 years. So I report accuracy for each year separately and say clearly that trust falls with distance.

**Is this AI?**
No. It is statistical machine learning: Prophet and ARIMA are statistical time-series models.

**Could the forecast be wrong for reasons the test cannot show?**
Yes. NASA's model has no pumping in it, and a forecast only continues past behaviour. It cannot know about new tubewells, a new policy or an unusually wet or dry year.

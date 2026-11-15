# Part 05 — explained simply

Revised on 15 November 2026: ARIMA is now the forecast shown (approved by the supervisor, Dr Raja Asif), and forecasts under the floor are flagged.

## The idea in one paragraph (with an everyday analogy)

Part 5 teaches the system to look ahead, and then checks how far that look-ahead can be trusted. Think of three weather forecasters who are new in town. Before you believe next week's forecast, you ask: "How good were your forecasts last year?" So we make all three sit a practice exam. We hide the last few years of data, ask for a forecast from an earlier date, and then compare the forecast with what really happened. The forecaster who did best in the exam, ARIMA, is the one whose forecast we show for June 2026 to May 2031. The exam result is the important part: it tells the user how much to trust each year of the forecast.

## New words (word → plain meaning)

| Word | Plain meaning |
|---|---|
| Forecast | A prediction of future values, made from the pattern in past values |
| ARIMA | The method whose forecast is shown. It predicts each month from the months just before it and from the same month a year earlier |
| Prophet | A comparison method. It fits a trend line plus a pattern that repeats every year. The proposal named it as the main method, but it lost the exam |
| Seasonal-naive | The simplest method: "same as the same month last year" |
| Model shown | The one method whose forecast users see on the map, graphs and reports. The others exist only to test it |
| Baseline | A very simple method that a clever method must beat to be worth using |
| Cut-off | A past month that we pretend is "today". The model sees nothing after it |
| Backtest | Forecasting from past cut-offs and comparing with what really happened |
| Horizon year | How far ahead a forecast looks. Year 1 is the first 12 months, year 5 is months 49 to 60 |
| RMSE | The typical size of a miss, in mm. Big misses count extra. Smaller is better |
| MAE | The plain average miss, in mm. Smaller is better |
| 80% band | The range a model gives around its forecast. The real value should fall inside it 8 times in 10 |
| Coverage | How often the real value really did fall inside the band |
| Setting | A dial that changes how a model behaves. It must be chosen by trying values out |
| Data leakage | Letting a model, or the person tuning it, see the answers before the exam. It makes results look better than they are |
| Fingerprint | A short code worked out from files. If the files change, the code changes |
| Floor | The lowest level a district's groundwater value returns to and does not go below |
| `below_floor` | A yes/no mark on a forecast: yes if the forecast is lower than any value the district has ever had |

## Walk through the code (each file: purpose, then its key lines explained)

### `core/config.py` — the rules of the exam

```python
MODEL_SHOWN = MODEL_ARIMA
```
This one line says which model's forecast users see. Every later part reads it from here, so the choice is written in exactly one place.

```python
TUNING_ORIGINS = ("2009-05", "2010-05", "2011-05", "2012-05")
REPORTING_ORIGINS = ("2017-05", "2018-05", "2019-05", "2020-05", "2021-05")
```
These are the cut-offs. The first group is used only to choose the settings. The second group is used only to report accuracy. Forecasts from the first group end in May 2017. Forecasts from the second group start in June 2017. So no month is in both.

### `core/forecast.py` — the three forecasting methods

```python
model = ARIMA(history.to_numpy(), order=order, seasonal_order=seasonal_order, trend=constant)
```
This sets up ARIMA with one of four candidate shapes.

```python
band = prediction.conf_int(alpha=1 - config.FORECAST_INTERVAL_WIDTH)
```
This asks ARIMA for its 80% band: the range it expects the real value to fall inside 8 times in 10.

```python
last_year = history.to_numpy()[-config.MONTHS_PER_YEAR:]
return forecast_table(np.resize(last_year, horizon))
```
This is the whole seasonal-naive method. It takes the last 12 values and repeats them, month for month.

```python
np.random.seed(config.FORECAST_RANDOM_SEED)
```
Prophet builds its band from random samples. This line fixes the "dice", so every rerun gives exactly the same band.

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
return rows[column] < rows["district_id"].map(lowest)
```
This is the floor rule. A forecast is marked `below_floor` when it is lower than the district's lowest real value. The forecast itself is left exactly as the model gave it.

### `core/clean.py` and `core/db.py` — storing the results

`core/clean.py` reads the three result files back and checks them. `core/db.py` has three tables: `forecasts`, `backtest_results` and `model_accuracy`. The database refuses forecast results that do not belong to the data it holds, and it checks every `below_floor` mark again with its own calculation.

### `core/plots.py` — three charts

It draws the error by horizon year, the band's coverage, and one example district (Quetta).

## What happens when you run it (step by step)

Command: `.\.venv\Scripts\python.exe -m core.evaluate`

1. It reads the cleaned monthly groundwater values (35 districts, 280 months).
2. It checks the cut-offs do not break the no-leakage rule.
3. It works out a fingerprint of the data, the settings and the forecasting code. If nothing changed since last time, it skips the slow part.
4. **Choosing settings.** From each of the 4 early cut-offs, every candidate setting forecasts 60 months. The best setting per model is chosen.
5. **Measuring accuracy.** From each of the 5 later cut-offs, the chosen settings forecast 60 months. These are compared with what really happened.
6. **Final forecast.** Each model is trained on all 280 months and forecasts June 2026 to May 2031. Forecasts under the floor are marked.
7. It saves three result files and a small record of the run in `data/processed/`.
8. It writes the accuracy report and three charts.

Then `.\.venv\Scripts\python.exe -m core.db` stores the results in the database.

## Try it yourself (safe experiments + how to undo them)

1. **See the skip working.** Run `.\.venv\Scripts\python.exe -m core.evaluate` again. It prints "Data, settings and code are unchanged, so the saved results were kept" and finishes in seconds. Then run `git status`: nothing has changed. Nothing to undo.
2. **Read the forecast shown from the database.** Run:
   `docker compose exec db psql -U groundwater -d groundwater -c "SELECT month, round(yhat_mm::numeric, 1) AS forecast, round(lower_mm::numeric, 1) AS low, round(upper_mm::numeric, 1) AS high, below_floor FROM forecasts WHERE district_id = 28 AND model = 'arima' ORDER BY month LIMIT 12;"`
   This shows Quetta's first forecast year with its band. It only reads, so there is nothing to undo.
3. **List the forecasts under the floor.** Run:
   `docker compose exec db psql -U groundwater -d groundwater -c "SELECT d.name, count(*) AS months FROM forecasts f JOIN districts d USING (district_id) WHERE f.below_floor AND f.model = 'arima' GROUP BY d.name ORDER BY months DESC;"`
   It lists the 8 districts. Nothing to undo.

## Questions my supervisor might ask (with short answers I can say in my own words)

**What is a backtest?**
I pretend it is an earlier date, forecast the next five years using only the data up to that date, and compare with what really happened. I did this from five dates, May 2017 to May 2021, for all 35 districts.

**How did you avoid data leakage?**
The settings were chosen using cut-offs from 2009 to 2012. Their forecasts end in May 2017. Accuracy was reported using cut-offs from 2017 to 2021. Their forecasts start in June 2017. No month is in both groups, and a test in the code stops the run if that is ever broken.

**Which model is shown, and why not Prophet as in the proposal?**
ARIMA. The proposal named Prophet, but in my test ARIMA had the lowest error in 28 of 35 districts and Prophet in 6. I took this to my supervisor, Dr Raja Asif, who approved showing ARIMA. Prophet and seasonal-naive are still stored, so anyone can check the comparison.

**Did you pick ARIMA only because it won the exam you then report?**
The decision was made after the results were seen, and my report says so. But I also checked the earlier cut-offs, which were not part of that decision. ARIMA won there too, in 28 of 35 districts. So the same model would have been picked from those alone.

**How accurate is the forecast?**
In the first year, ARIMA's typical miss in the middle district is about 5 mm. From the second year on it is about 15 to 16 mm. A district's values usually move within a range of about 90 mm, so the first year is useful and later years are rough.

**Does ARIMA beat the simple baseline?**
Clearly in the first year: 5.3 mm against 7.6 mm. Over all five years only a little: 14.5 mm against 15.4 mm. I say this openly.

**Can I trust the 80% band?**
Yes, roughly. ARIMA's band held the real value 89%, 82%, 82%, 79% and 80% of the time in years 1 to 5. That is close to the 80% it promises, so the band is about the right width. Prophet's band was too narrow in later years (down to 69%).

**What is the "floor" you found?**
Each district's value has a lowest level it returns to and stays on. About a quarter of all values sit on it. I searched NASA's documentation: no lower limit is stated anywhere I could read. NASA's sources do say the model holds water only down to the bedrock, which fits a floor, but that link is my own inference.

**What do you do when a forecast goes below the floor?**
I do not change it. I mark it with a `below_floor` flag in the database so the map and the report can show it. For ARIMA this happens in 19 of 2,100 forecast months, in 8 districts, and by 1.6 mm at most.

**Why forecast five years if later years are so uncertain?**
The proposal asks for 1 to 5 years. So I report accuracy for each year separately and say clearly that trust falls with distance.

**Is this AI?**
No. It is statistical machine learning: ARIMA and Prophet are statistical time-series models.

**Could the forecast be wrong for reasons the test cannot show?**
Yes. NASA's model has no pumping in it, and a forecast only continues past behaviour. It cannot know about new tubewells, a new policy or an unusually wet or dry year.

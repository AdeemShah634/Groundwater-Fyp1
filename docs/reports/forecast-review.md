# Forecast review (step A6)

22 November 2026 · data to September 2026 · candidates and rule fixed in `CLAUDE.md` section 9 and pushed before any
result was seen (commit `83375be`)

**Update (step A8, 23 November 2026):** with ARIMA with recent rain added, the rule passed and the model shown is
now the average of the best two (floor-aware ARIMA and ARIMA with recent rain). See section 11. Sections 1 to 9
describe step A6 as it happened.

Groundwater values are stored water in mm, not depth to the water table. Every value is an average over a whole
district at about 28 km resolution, not a single-well measurement.

## In short

The review asked two questions: does the forecast look too good to be true because it is cheating, and can a
stronger model give much more accurate results?

- **The forecast is not cheating.** No forecast ever sees the months it is tested on. A permanent test on the real
  data now proves it on every run (section 1).
- **It looks smooth because it is the most likely path.** The line is roughly what a typical year would bring; real
  years vary a lot (section 2). The dashboard now labels it that way and shows past forecasts beside what really
  happened.
- **Four new candidates were tested fairly: floor-aware ARIMA, the average year, Holt-Winters (ETS) and the average
  of the best two.** The rule fixed beforehand **stopped**. The choosing cut-offs pick floor-aware ARIMA, but the
  reporting cut-offs pick the average of the best two. The two groups disagree (section 4).
- **No candidate is meaningfully more accurate than ARIMA.** On the reporting cut-offs the best candidate's score is
  0.18 mm (1.3%) lower than ARIMA's, and it is lower than ARIMA's in only 16 of 35 districts. Every new candidate's 80%
  band is too narrow: it held the real value in only 47% to 70% of months, against ARIMA's 79% to 89%.
- **The project owner kept ARIMA as the model shown** (22 November 2026). The candidates stay stored as comparisons.
- **One candidate solves the floor problem.** Floor-aware ARIMA's new forecast goes under a district's lowest real
  value in 20 months, by 0.5 mm at most. ARIMA's goes under in 156 months, by up to 8.23 mm (section 4.5).
- **The limit is the weather that has not happened yet, not the model.** In the flood year July 2022 to June 2023
  every model missed by 32 to 36 mm (RMSE), against 8 to 11 mm in other months (section 5).

## 1. Is the forecast cheating? The leakage audit

Leakage means a model sees, while it is fitted, information it would not have had at the time of the forecast. Six
safeguards rule it out. The first five run with the project's tests:

| Safeguard | What it proves |
|---|---|
| The strict split (`evaluate.check_cutoffs`) | Every forecast from a choosing cut-off ends by May 2017; every reported forecast starts in June 2017. No month both chooses a setting and measures accuracy. A change of cut-offs that broke this stops the run. |
| `test_a_model_is_only_ever_given_the_months_up_to_its_cutoff` | A model is handed exactly the months up to its cut-off, never one more. |
| `test_the_months_used_for_reporting_cannot_change_the_choice` | Replacing every month after May 2017 with wild values leaves every setting choice unchanged. |
| `test_changing_the_months_after_a_cutoff_cannot_change_the_forecast_made_from_it` | The same on a made-up series. |
| **New:** `test_on_the_real_data_the_months_after_a_cutoff_cannot_change_a_forecast_made_from_it` | On Quetta's real record, every fitted model with its chosen setting: every month after the May 2017 cut-off is raised by 100 mm. Every forecast and band made from that cut-off stays exactly the same, and equals the forecast stored in the saved backtest file. |
| Settings fixed before results | The candidate settings and both model rules (A4 and A6) were written down and pushed before any of their results existed. |

**Verdict: no leakage.** The forecast's good look has another cause.

## 2. Why the forecast looks "perfect"

A forecast five years ahead cannot know whether each coming wet season will be wet or dry. The best it can do is the
most likely path: roughly what a typical year would bring. ARIMA's chosen order, (1,0,0)(0,1,1,12), returns to a
smoothed version of the recent years' seasonal pattern. A smooth line that repeats each year looks confident; the 80%
band beside it shows how far a real month may stray.

Real years differ a lot. In the middle district the same calendar month differs from one year to the next by 8.8 mm
(standard deviation; 4.4 mm to 18.2 mm across the 35 districts). Which way a coming year will go is not in any past
data.

What changed on the dashboard:

- The forecast line is labelled **"most likely path"**, and its note says real years vary a lot and no forecast can
  know a flood or a drought in advance.
- Each district's panel has a new graph, **"Past forecasts against what happened"**. It draws the ARIMA forecast made
  at the May 2017, May 2019 or May 2021 cut-off beside the real record, with that forecast's typical miss and band
  coverage. For Quetta: 11.0 mm, 13.0 mm and 12.4 mm (RMSE), with 80%, 78% and 82% of real months inside the band.

## 3. What was tested

| Model | Idea | Settings tried (choosing score, mm) | Chosen |
|---|---|---|---|
| ARIMA (shown) | Each month from the months before it and the same month a year earlier | 4 orders: 7.54 to 10.53 | (1,0,0)(0,1,1,12) |
| **Floor-aware ARIMA** | ARIMA on log(value − the history's lowest value + 0.5 mm): no forecast or band can go more than 0.5 mm under that lowest value, and the band is wider upwards | The 4 ARIMA orders × 2 ways back to mm. Median: 6.50 to 15.52. Mean: 11.09 to about 10¹⁷ | (1,0,0)(0,1,1,12), median |
| **Average year** | Each calendar month's average over the history; band: that month's 10th to 90th percentile | Nothing to choose: 7.33 | — |
| **Holt-Winters (ETS)** | Exponential smoothing with additive error and season | No trend 9.33; damped trend 9.62 | No trend |
| **Average of the best two** | The equal average of the two fitted models (seasonal-naive excluded) with the lowest choosing scores, and of their bands | Made from the choice: 6.71 | Floor-aware ARIMA + average year |
| Prophet | Trend line that may bend, plus a yearly pattern | 4 trend settings | changepoint_prior_scale=0.01 |
| Seasonal-naive (yardstick) | Repeats the same month of the last year seen | — | — |

The "mean" way back to mm adds half the forecast's variance before turning the log back into mm. With the two orders
that take month-to-month differences (d = 1), that variance grows month after month, and the forecasts became absurd
(around 10¹⁶ to 10¹⁷ mm). The choosing cut-offs rejected them, as the rule intends. Two floor-aware ARIMA fits stopped before settling;
they are kept and counted as marked, as every model's are.

The rule (CLAUDE.md section 9, fixed beforehand), on Part 5's score (a model's RMSE in each district over every
forecast from a group of cut-offs, averaged over the 35 districts):

1. Choose: of every model except seasonal-naive, the lowest score on the choosing cut-offs (2009-05 to 2012-05).
2. Confirm: the chosen model must also have the lowest score of those models on the reporting cut-offs (2017-05 to
   2021-05). If not, stop and report.
3. Seasonal-naive is only the yardstick: if it scores lower than the chosen model on either group, stop and report.
4. A chosen and confirmed model other than ARIMA becomes the model shown only after the project owner's OK.

## 4. Results

### 4.1 Scores and the rule

| Model | Score, choosing (mm) | Districts won, choosing | Score, reporting (mm) | Districts won, reporting |
|---|---:|---:|---:|---:|
| Floor-aware ARIMA | **6.50** | 20 | 14.15 | 10 |
| Average of the best two | 6.71 | 11 | **14.06** | 6 |
| Average year | 7.33 | 4 | 14.35 | 8 |
| ARIMA (shown) | 7.54 | 0 | 14.23 | 9 |
| Seasonal-naive (yardstick) | 9.11 | 0 | 15.59 | 1 |
| Holt-Winters (ETS) | 9.33 | 0 | 15.85 | 1 |
| Prophet | 10.74 | 0 | 15.16 | 0 |

1. Choose: floor-aware ARIMA (6.50 mm).
2. Confirm: **fails.** The average of the best two (14.06 mm) scores lower than floor-aware ARIMA (14.15 mm) on the
   reporting cut-offs. The two groups disagree, so the rule **stops**.
3. Seasonal-naive scores lower than floor-aware ARIMA on neither group (9.11 against 6.50; 15.59 against 14.15).

Floor-aware ARIMA's lead over ARIMA is 1.04 mm (14%) on the choosing cut-offs, but only 0.08 mm (0.6%) on the
reporting cut-offs, whose forecasts include the 2022 floods. A lead that does not carry over from one period to the
next is not evidence that a model is better.

### 4.2 Error by horizon year

The middle district's RMSE (mm), reporting cut-offs only.

| Horizon | ARIMA | Prophet | Seasonal-naive | Floor-aware ARIMA | Average year | Holt-Winters (ETS) | Average of the best two |
|---|---:|---:|---:|---:|---:|---:|---:|
| Year 1 | 5.34 | 5.89 | 7.56 | 5.35 | 5.76 | 5.18 | 5.24 |
| Year 2 | 15.62 | 15.79 | 16.11 | 15.39 | 15.12 | 18.20 | 14.91 |
| Year 3 | 14.77 | 15.90 | 15.73 | 15.59 | 15.08 | 15.52 | 15.09 |
| Year 4 | 15.92 | 16.75 | 17.13 | 16.19 | 16.34 | 16.51 | 15.73 |
| Year 5 | 15.53 | 16.87 | 16.87 | 15.95 | 15.74 | 17.04 | 15.71 |

Every model's error roughly triples after year 1. From year 2 on, ARIMA, floor-aware ARIMA, the average year and the
average of the best two are within 0.9 mm of each other in every year.

### 4.3 District by district against ARIMA

Whole-horizon RMSE per district on the reporting cut-offs, compared with ARIMA's:

| Model | Lower than ARIMA in | Change in the middle district |
|---|---:|---:|
| Average of the best two | 16 of 35 districts | +0.06 mm |
| Floor-aware ARIMA | 14 of 35 | +0.25 mm |
| Average year | 9 of 35 | +0.03 mm |
| Prophet | 6 of 35 | +1.09 mm |
| Holt-Winters (ETS) | 3 of 35 | +0.54 mm |
| Seasonal-naive | 1 of 35 | +1.28 mm |

No candidate is lower than ARIMA in most districts, and in the middle district every candidate's error is slightly
higher than ARIMA's.

### 4.4 The 80% bands

Share of real values inside each band, over all districts and reporting cut-offs (%):

| Horizon | ARIMA | Prophet | Floor-aware ARIMA | Average year | Holt-Winters (ETS) | Average of the best two |
|---|---:|---:|---:|---:|---:|---:|
| Year 1 | 88.6 | 85.0 | 69.9 | 51.7 | 93.6 | 64.4 |
| Year 2 | 82.1 | 75.3 | 60.5 | 47.1 | 92.8 | 56.9 |
| Year 3 | 82.2 | 74.7 | 66.9 | 54.1 | 96.6 | 62.4 |
| Year 4 | 78.8 | 70.2 | 61.0 | 50.2 | 96.7 | 57.2 |
| Year 5 | 80.3 | 69.3 | 63.0 | 52.1 | 96.6 | 58.8 |

An 80% band should hold about 80%. ARIMA's does. The bands of floor-aware ARIMA, the average year and the average of
the best two are too narrow: they claim more certainty than their record supports. Holt-Winters' band is too wide; in
the new forecast it grows from 39 mm in year 1 to 118 mm in year 5. ARIMA's band is 25 to 29 mm wide.

### 4.5 The floor

| Model | New forecast: months under the district's lowest real value | Backtest: forecasts under that value (%) | Backtest: band's lower end more than 0.5 mm under it (%) |
|---|---:|---:|---:|
| ARIMA | 156 | 2.0 | 79.7 |
| Prophet | 266 | 45.9 | 86.4 |
| Seasonal-naive | 0 | 0.0 | no band |
| Floor-aware ARIMA | 20 (0.5 mm under at most) | 1.0 | 0.0 |
| Average year | 0 | 0.0 | 0.0 |
| Holt-Winters (ETS) | 1,270 | 25.1 | 97.9 |
| Average of the best two | 0 | 0.0 | 0.0 |

Floor-aware ARIMA does what it was built for: its forecasts and bands respect the lowest level the districts return
to. ARIMA's forecasts stay flagged `below_floor` wherever they fall under it, and are never changed.

## 5. Where every model fails

Reporting forecasts, July 2022 to June 2023 (the year of the 2022 floods) against all other months:

| Model | RMSE in the flood year (mm) | RMSE in other months (mm) | Average miss in the flood year (mm; negative = too low) |
|---|---:|---:|---:|
| ARIMA | 32.45 | 9.08 | −16.56 |
| Prophet | 35.57 | 8.68 | −22.24 |
| Seasonal-naive | 34.31 | 10.38 | −19.52 |
| Floor-aware ARIMA | 34.00 | 7.95 | −19.90 |
| Average year | 32.43 | 9.31 | −16.31 |
| Holt-Winters (ETS) | 34.50 | 11.25 | −18.94 |
| Average of the best two | 33.14 | 8.35 | −18.11 |

The largest misses of the model shown are all in September 2022: in Jhal Magsi ARIMA forecast 371 to 372 mm from
each of four cut-offs, and the real value was 518 mm (a miss of 146 to 147 mm); in Jaffarabad, 383 mm against 519 mm.
Floor-aware ARIMA is the most accurate model in ordinary months (7.95 mm) but misses the floods by more, because it
holds closer to the floor.

## 6. Why "very close" five-year forecasts are impossible here

- **The error is set by the coming weather.** Year 1 is forecast to about 5 mm. From year 2 on, every model's error
  is about 15 mm, roughly three times as much, because which years will be wet or dry is unknown.
- **Floods dominate the error.** A flood year triples or quadruples the typical miss of every model. No method that
  sees only past groundwater, or past rainfall, can know a flood five years ahead.
- **Tuning harder does not help.** The candidate that beat ARIMA by 14% in the earlier period beat it by only 0.6% in
  the later one.
  Choosing among more models on the same data mostly fits that period's chance features.
- **What would help** is information about the coming wet seasons. It does not exist five years ahead, and the
  project's method deliberately uses no rainfall input for the forecast (CLAUDE.md section 3).

## 7. Decision

The rule stopped, so no model was switched automatically. The project owner kept **ARIMA** as the model shown on 22
November 2026:

- no candidate passed the rule's confirmation step;
- on the reporting cut-offs ARIMA's score is within 0.18 mm (1.3%) of the best;
- ARIMA's 80% band is the only honest one among the leading models;
- ARIMA remains the model already approved for the project.

The four candidates stay stored in `forecasts`, `backtest_results` and `model_accuracy`, labelled by model, and appear
on the website's forecast accuracy page and in the accuracy report. Floor-aware ARIMA's handling of the floor is
recorded as a finding for the final report.

## 8. Limitations

- **The same cut-offs as Part 5.** Five reporting cut-offs, all in May; their forecasts overlap and are not
  independent tests. Districts rise and fall together, so 35 districts are not 35 separate pieces of evidence.
- **The two periods differ.** The choosing forecasts cover 2009 to 2017, the reporting forecasts 2017 to 2026,
  including the GRACE gap and the 2022 floods. Rankings changed between them (section 4.1).
- **The average of the best two was built from the choosing scores**, like every model's setting. It is judged on the
  reporting cut-offs, which had no part in that choice.
- **The A4 choice of ARIMA was made with the reporting results in view**, and this review uses the same reporting
  cut-offs; the reports say so.
- **The floor** remains an inference: NASA states no lower limit for these values (Part 5).

## 9. What changed in the system

| Where | Change |
|---|---|
| `core/forecast.py` | Floor-aware ARIMA, average year and Holt-Winters (ETS); ARIMA's fitting shared by both ARIMA models |
| `core/evaluate.py` | The average of the best two, made from the stored rows (nothing more is fitted); report text for seven models |
| `core/model_choice.py` | The rule chooses among every candidate; each district's past forecasts for the website |
| `core/config.py` | The four models, their settings, colours (validated palette slots 4 to 7) and marker shapes; the dashboard notes; no personal names |
| `core/db.py`, `api/` | `GET /api/districts/{id}/track-record` |
| `web/` | "Past forecasts against what happened" in each district panel; "most likely path"; seven models on the accuracy page |
| `tests/` | Tests for every new model, the average of the best two, the rule with more candidates, the endpoint, and the permanent leakage test on the real data |

## 10. The map's outlook (step A7, 23 November 2026)

**The problem.** From about ten months ahead, ARIMA's forecast is a typical year. A typical value ranks in the middle
of the district's own record, so the map turned Stable: 98–99% of district-months in forecast years 2 to 5. On a map,
"Stable" reads as "safe", but here it only meant "the forecast cannot tell".

**Two ways that do not help.** The dry end of the 80% band would show 95–97% Severe in every year, the opposite
extreme. The band spans more than one stress level in about 100% of district-months, even one month ahead, because
many districts sit on the floor.

**The test (rule fixed beforehand, commit `d612588`).** In blocks of three forecast months, the forecast's chance of a
Critical-or-worse month (read from its own 80% band as a normal distribution) was scored with the Brier score against
always saying the usual share of such months (21.1%). A block has skill when the forecast scores lower; the map's
outlook ends before the first block without skill on both groups of cut-offs.

| Months ahead | Choosing cut-offs: forecast / usual | Reporting cut-offs: forecast / usual | Skill on both |
|---|---:|---:|---|
| 1–3 | 0.107 / 0.076 | 0.197 / 0.321 | No |
| 4–6 | 0.134 / 0.068 | 0.225 / 0.300 | No |
| 7–9 | 0.113 / 0.100 | 0.261 / 0.281 | No |
| 10–12 | 0.092 / 0.090 | 0.348 / 0.311 | No |

No block of the 20 has skill on the choosing cut-offs, so **the outlook is 0 months**. The full table is on the
website's forecast accuracy page. *(Update, 27 November 2026: the website no longer shows this table; all 20 blocks
are in Appendix A at the end of this report.)*

**Why.** The two periods were very different, and the forecast's chances hardly moved:

| Forecasts | Chance the forecast gave (years 1–5) | Months that really were Critical or worse |
|---|---:|---:|
| From the choosing cut-offs, 2009–2017 (a wet period) | about 24–25% | 5–12% |
| From the reporting cut-offs, 2017–2026 (a dry period) | 27–30% | 29–45% |

In the wet period the forecast overstated stress; in the dry one it understated it. The share of stressed months
depends on whether the coming years are wet or dry, which no forecast here can know.

**Decision.** The project owner applied the rule (23 November 2026): the map, its summary card and the static
forecast maps show forecast months as "no reliable outlook" (grey with dots) instead of a stress level. Each
district's graph still shows the forecast and its 80% band; the levels stay stored in `stress_monthly`; the forecast
accuracy page shows the test. For which districts need attention in the coming years, the risk ranking is the right
screen: it uses the 20-year trend, the recent rainfall and the extraction pressure.

**Update (24 November 2026).** The project owner decided to show the forecast's stress level in every forecast month
again, labelled "typical-year level, not reliable in past tests" on the map, its banner, the summary card and the
district card. The test above is unchanged and still shown on the forecast accuracy page; from mid-2027 almost every
district comes out Stable, because the forecast is a typical year.

## 11. Recent rain as an input (step A8, 23 November 2026)

**Why.** Rain is the one piece of information that could add skill. Rain that will fall is unknown, so A8 tested only
rain that had already fallen. The candidate and the rule were fixed beforehand (commit `7dcd785`).

**The candidate.** ARIMA with recent rain: each of the four ARIMA orders with one input, the district's rain over the 3
or the 12 months before each month (8 settings). After the cut-off each month's rain is that calendar month's average
over the history: a typical year. The permanent leakage test now raises every month after the cut-off by 100 mm,
groundwater and rain alike, and no forecast moves. The 3-month window beat the 12-month window for every order; the
chosen setting is (1,0,0)(1,0,0,12) with constant, rain of the last 3 months.

| Model | Score, choosing (mm) | Districts won, choosing | Score, reporting (mm) | Districts won, reporting |
|---|---:|---:|---:|---:|
| Average of the best two (floor-aware ARIMA + ARIMA with recent rain) | **6.40** | 15 | **13.86** | 5 |
| Floor-aware ARIMA | 6.50 | 13 | 14.15 | 7 |
| ARIMA with recent rain | 7.05 | 3 | 13.95 | 12 |
| Average year | 7.33 | 4 | 14.35 | 6 |
| ARIMA | 7.54 | 0 | 14.23 | 3 |
| Seasonal-naive | 9.11 | 0 | 15.59 | 1 |
| Holt-Winters (ETS) | 9.33 | 0 | 15.85 | 1 |
| Prophet | 10.74 | 0 | 15.16 | 0 |

**The rule passed.** (1) The average of the best two has the lowest choosing score; (2) it also has the lowest
reporting score; (3) seasonal-naive is lower on neither group. Step 4 needed the project owner's OK.

| | ARIMA | Average of the best two | ARIMA with recent rain |
|---|---|---|---|
| Reporting score | 14.23 mm | 13.86 mm (2.6% lower) | 13.95 mm (2.0% lower) |
| Districts where it beats ARIMA (reporting) | | 21 of 35 | 23 of 35 |
| Middle district's RMSE, year 1 / year 5 | 5.34 / 15.53 mm | 5.34 / 14.93 mm | 5.47 / 14.62 mm |
| 80% band held the real value (years 1–5) | 79–89% | 76–88% | 80–88% |
| Band width in the new forecast, year 1 / year 5 | 25 / 29 mm | 15 / 21 mm | 22 / 24 mm |
| New forecast months under the floor | 156 | 37 | 50 |
| Outlook (A7 test) | 0 months | 0 months | 0 months |

**What the numbers say, plainly.**
- The gain is modest: 2.6% on the reporting cut-offs, and it comes from years 2 to 5. In the first three months ARIMA
  with recent rain was not better (4.79 mm against ARIMA's 4.70). Its chosen order returns to the long-run level, shaped
  by the typical rain pattern; knowing the recent rain did not sharpen the next months.
- Unlike the A6 candidates, the new models' bands are honest: they held about the 80% they promise.
- By district count ARIMA with recent rain is best in 12 districts and the average of the best two in 5; the accuracy
  report and the website say so wherever the forecast is shown.
- Rain did not create skill at telling stressed districts apart: the outlook stays 0 months.

**Decision.** The project owner approved the switch on 23 November 2026: `MODEL_SHOWN` is the average of the best two.
ARIMA, the model shown from Part 5 to A7, is kept as a comparison. On the dashboard, Quetta's past forecasts from May
2017, May 2019 and May 2021 now miss by 9.8, 11.9 and 10.5 mm (RMSE), with 78%, 77% and 80% of real months inside the
band (ARIMA: 11.0, 13.0 and 12.4 mm).

## 12. Other models tried, and the simpler set (BUILD_PLAN_V3 step S2, 26 November 2026)

**Why.** The project owner simplified the forecasting to the two models the approved proposal names, ARIMA and Prophet,
with two yardsticks, so that every model shown can be explained and checked. The state before is the Git tag `pre-v3`
(commit `d9e5a9f`); the plan was committed before any new result was computed (commit `b906a43`).

**Removed.** Floor-aware ARIMA, Holt-Winters (ETS), ARIMA with recent rain and the average of the best two left the
code, the pipeline, the database, the API and the dashboard. Their code and result files stay in Git at `pre-v3`, and
this report keeps their record (sections 3, 4 and 11).

**Kept.** ARIMA and Prophet as the forecasting models; seasonal-naive and the average year, now called the **normal
year**, as yardsticks. A yardstick is a simple forecast that a model must beat; it is never the model shown.

**Every model on the last data (to September 2026), before the removal.** Part 5's score: each district's RMSE over
every forecast from a group of cut-offs, averaged over the 35 districts. These are the figures of section 11, worked out
again from the `pre-v3` result files.

| Model | Now | Score, choosing (mm) | Score, reporting (mm) | Districts won, reporting (of 8 models) | 80% band held the real value, reporting |
|---|---|---:|---:|---:|---:|
| Average of the best two | removed | 6.40 | 13.86 | 5 | 80% |
| Floor-aware ARIMA | removed | 6.50 | 14.15 | 7 | 64% |
| ARIMA with recent rain | removed | 7.05 | 13.95 | 12 | 82% |
| Normal year (average year) | yardstick | 7.33 | 14.35 | 6 | 51% |
| ARIMA | **model shown** | 7.54 | 14.23 | 3 | 82% |
| Seasonal-naive | yardstick | 9.11 | 15.59 | 1 | no band |
| Holt-Winters (ETS) | removed | 9.33 | 15.85 | 1 | 95% |
| Prophet | comparison | 10.74 | 15.16 | 0 | 75% |

**The rule on the simpler set.** Part 5's rule between ARIMA and Prophet: ARIMA has the lower score on the choosing
cut-offs (7.54 against 10.74 mm) and again on the reporting cut-offs (14.23 against 15.16 mm), and seasonal-naive scores
lower on neither group (9.11 and 15.59 mm). ARIMA is the model shown again. Both scores were known before the rule was
applied: the rule confirmed ARIMA under the same test as before; it found nothing new.

**Same numbers.** Removing the other models changed nothing for the models kept. Every cell of the backtest file
(75,600 rows), the accuracy file (1,400 rows) and the forecast file (8,400 rows), and every chosen setting, equals the
`pre-v3` files for ARIMA, Prophet, seasonal-naive and the normal year.

**What the removal costs, plainly.**
- The forecast shown is a little less accurate. On the reporting cut-offs the average of the best two scored 13.86 mm,
  2.6% lower than ARIMA's 14.23 mm, and ARIMA with recent rain 13.95 mm (2.0% lower). Both were lower on the choosing
  cut-offs too (6.40 and 7.05 against 7.54 mm).
- More forecast months fall under the floor: 156 for ARIMA, against 37 for the average of the best two. All are
  flagged, none is changed.
- ARIMA's band stays honest: it held the real value in 79–89% of months in each horizon year (reporting cut-offs).
- In the comparison of the four methods kept, ARIMA has the lowest error in 19 of the 35 districts on the reporting
  cut-offs, more than any other (among all eight models it had 3).

**The normal year against ARIMA.** The yardstick comes close. On the choosing cut-offs it scored lower than ARIMA
(7.33 against 7.54 mm) and had the lowest error in 23 of the 35 districts (ARIMA 6), so the choice of ARIMA rests on the
reporting cut-offs, where ARIMA is slightly lower (14.23 against 14.35 mm; 19 districts against 9). The middle
district's RMSE per horizon year, reporting cut-offs (mm):

| Horizon year | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| ARIMA | 5.3 | 15.6 | 14.8 | 15.9 | 15.5 |
| Normal year | 5.8 | 15.1 | 15.1 | 16.3 | 15.7 |
| Prophet | 5.9 | 15.8 | 15.9 | 16.8 | 16.9 |
| Seasonal-naive | 7.6 | 16.1 | 15.7 | 17.1 | 16.9 |

BUILD_PLAN_V3 summarises the earlier reviews as "beyond about a year, no model beat a normal year". The numbers say
something more precise. Beyond the first year ARIMA stays within 0.5 mm of the normal year (behind it in year 2, ahead
in years 3 to 5). The best removed models were ahead of it by up to 1.8 mm, about 11%, in year 4 (ARIMA with recent
rain) and about 1 mm in year 5. Prophet, seasonal-naive and Holt-Winters were behind it in every year from year 2.
So beyond the first year no model was far better than a normal year, but some were a little better. Step S3 tests how
far ahead the monthly forecast beats both yardsticks, block by block.

**Outlook.** The A7 outlook test gave 0 months for ARIMA, the average of the best two and ARIMA with recent rain alike
(section 11), so the removal does not change it.

## Appendix A. The outlook test, all 20 blocks (step A7)

Until step F2 (27 November 2026) the website's model comparison page showed this table under "Details for experts".
The project owner shortened the page for a short presentation; the table is kept here as the written record.

Model: ARIMA, the model shown. Each cell is the Brier score of the forecast's chance of a Critical-or-worse month,
then that of always saying the usual share of such months. Lower is better; a block has skill on a group of cut-offs
when the forecast's score is lower. From the stored backtest, data to September 2026.

| Months ahead | Choosing cut-offs: forecast / usual | Reporting cut-offs: forecast / usual | Skill on both |
|---|---:|---:|---|
| 1–3 | 0.107 / 0.076 | 0.197 / 0.321 | No |
| 4–6 | 0.134 / 0.068 | 0.225 / 0.300 | No |
| 7–9 | 0.113 / 0.100 | 0.261 / 0.281 | No |
| 10–12 | 0.092 / 0.090 | 0.348 / 0.311 | No |
| 13–15 | 0.114 / 0.076 | 0.307 / 0.343 | No |
| 16–18 | 0.125 / 0.057 | 0.270 / 0.283 | No |
| 19–21 | 0.091 / 0.079 | 0.206 / 0.203 | No |
| 22–24 | 0.076 / 0.074 | 0.268 / 0.232 | No |
| 25–27 | 0.107 / 0.074 | 0.231 / 0.242 | No |
| 28–30 | 0.157 / 0.105 | 0.202 / 0.190 | No |
| 31–33 | 0.131 / 0.123 | 0.190 / 0.173 | No |
| 34–36 | 0.100 / 0.093 | 0.261 / 0.232 | No |
| 37–39 | 0.110 / 0.074 | 0.206 / 0.210 | No |
| 40–42 | 0.162 / 0.118 | 0.188 / 0.166 | No |
| 43–45 | 0.192 / 0.177 | 0.217 / 0.193 | No |
| 46–48 | 0.098 / 0.094 | 0.328 / 0.279 | No |
| 49–51 | 0.091 / 0.057 | 0.240 / 0.245 | No |
| 52–54 | 0.152 / 0.122 | 0.226 / 0.224 | No |
| 55–57 | 0.197 / 0.184 | 0.188 / 0.181 | No |
| 58–60 | 0.101 / 0.097 | 0.255 / 0.205 | No |

The rest of that section of the page is recorded elsewhere: the reliable horizon H and its table per 3-month block in
`docs/reports/tiered-outlook.md` (section 1); the chance of Severe and its Brier scores in the same report (section
2); "Other models tried" in section 12 above; and the note on how the model shown was chosen (the verdict and the
check on the choosing cut-offs) in `docs/reports/part-05-accuracy.md`, "Summary".

Data source: NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS.

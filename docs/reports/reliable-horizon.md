# The reliable horizon H (step S3)

Written by `python -m scripts.run_pipeline` from the saved backtest results: do not edit it by hand. Values are groundwater stored in mm, each an average over a whole district at about 28 km resolution, not a measurement at a single well.

**H = 0 months.** H counts the forecast months, from month 1 on, that passed the rule below without a gap.

## In simple words

The monthly forecast was tested on the past, as if it had been made at each cut-off, 3 months ahead at a time. A block of 3 months counts as reliable only if ARIMA, the model shown, beat both simple guesses (the same month last year, called seasonal-naive, and the usual level for that month, called the normal year) in most districts (at least 18 of 35), and its 80% range held the real value at least 70% of the time, in both groups of past tests. H is where the first block fails.

Not even months 1 to 3 were reliable: on the choosing cut-offs, ARIMA beat both yardsticks in only 12 of 35 districts, where 18 are needed (it beat Seasonal-naive in 32 and Normal year in 13). No later block was reliable on both groups either. Taken one group at a time, 2 of 20 blocks passed on the choosing (2009-05 to 2012-05) cut-offs and 7 of 20 on the reporting (2017-05 to 2021-05) cut-offs.

## The rule

- Fixed in `core/config.py` on 27 November 2026 and committed before it was run on the real data. Already seen then: the errors per horizon year and over all 60 months (step S2). Not yet computed then: any 3-month figure.
- The 60 forecast months are split into blocks of 3 (months 1–3, 4–6, …, 58–60).
- A block is reliable only if, on both groups of cut-offs, the choosing (2009-05 to 2012-05) and the reporting (2017-05 to 2021-05) ones, ARIMA:
  - (a) has a lower RMSE (the typical size of a miss in mm; large misses count more) than Seasonal-naive and Normal year in at least 18 of the 35 districts, the same districts beating both (a tie is no win); and
  - (b) has an 80% band that held the real value at least 70% of the time, all districts, cut-offs and months of the block counted together.
- H is the end of the last reliable block, counting from month 1 without a gap. H can be 0.
- A district's RMSE in a block comes from only 12 forecasts on the choosing cut-offs and 15 on the reporting ones, so the district counts move with chance.
- ARIMA's setting was chosen on the choosing cut-offs (Part 5), which if anything favours it there.

## Result per block

| Months ahead | Choosing: districts where ARIMA beat both (of 35) | Choosing: band held | Reporting: districts where ARIMA beat both (of 35) | Reporting: band held | Reliable |
|---|---:|---:|---:|---:|---|
| 1–3 | 12 | 91% | 20 | 97% | no (choosing) |
| 4–6 | 4 | 88% | 15 | 95% | no (choosing and reporting) |
| 7–9 | 7 | 98% | 23 | 89% | no (choosing) |
| 10–12 | 3 | 90% | 21 | 73% | no (choosing) |
| 13–15 | 8 | 95% | 1 | 90% | no (choosing and reporting) |
| 16–18 | 12 | 91% | 0 | 78% | no (choosing and reporting) |
| 19–21 | 17 | 99% | 7 | 86% | no (choosing and reporting) |
| 22–24 | 8 | 96% | 7 | 75% | no (choosing and reporting) |
| 25–27 | 22 | 100% | 12 | 90% | no (reporting) |
| 28–30 | 8 | 94% | 19 | 79% | no (choosing) |
| 31–33 | 11 | 97% | 9 | 86% | no (choosing and reporting) |
| 34–36 | 10 | 91% | 17 | 74% | no (choosing and reporting) |
| 37–39 | 2 | 97% | 21 | 88% | no (choosing) |
| 40–42 | 13 | 96% | 18 | 71% | no (choosing) |
| 43–45 | 12 | 93% | 18 | 86% | no (choosing) |
| 46–48 | 9 | 91% | 2 | 70% | no (choosing and reporting) |
| 49–51 | 19 | 99% | 12 | 88% | no (reporting) |
| 52–54 | 17 | 100% | 5 | 72% | no (choosing and reporting) |
| 55–57 | 15 | 92% | 13 | 88% | no (choosing and reporting) |
| 58–60 | 12 | 91% | 17 | 73% | no (choosing and reporting) |

## Errors per block

Part 5's score: each district's RMSE in the block, averaged over the districts (mm).

**The choosing (2009-05 to 2012-05) cut-offs**

| Months ahead | ARIMA (mm) | Seasonal-naive (mm) | Normal year (mm) | ARIMA beat Seasonal-naive | ARIMA beat Normal year | ARIMA beat both |
|---|---:|---:|---:|---:|---:|---:|
| 1–3 | 6.97 | 9.56 | 6.80 | 32 | 13 | 12 |
| 4–6 | 6.98 | 7.10 | 5.65 | 18 | 6 | 4 |
| 7–9 | 7.10 | 8.19 | 6.84 | 18 | 14 | 7 |
| 10–12 | 8.98 | 13.47 | 8.34 | 32 | 6 | 3 |
| 13–15 | 6.96 | 7.47 | 6.45 | 20 | 12 | 8 |
| 16–18 | 5.66 | 5.56 | 5.50 | 17 | 23 | 12 |
| 19–21 | 7.08 | 8.13 | 6.97 | 20 | 23 | 17 |
| 22–24 | 7.27 | 5.83 | 7.41 | 11 | 31 | 8 |
| 25–27 | 4.72 | 6.68 | 4.92 | 28 | 26 | 22 |
| 28–30 | 4.90 | 6.98 | 4.66 | 26 | 12 | 8 |
| 31–33 | 7.60 | 7.95 | 7.49 | 18 | 18 | 11 |
| 34–36 | 9.04 | 12.71 | 8.95 | 31 | 14 | 10 |
| 37–39 | 6.24 | 8.65 | 5.84 | 23 | 7 | 2 |
| 40–42 | 4.81 | 6.90 | 4.55 | 25 | 18 | 13 |
| 43–45 | 8.27 | 7.21 | 8.22 | 14 | 22 | 12 |
| 46–48 | 8.37 | 8.50 | 8.37 | 17 | 26 | 9 |
| 49–51 | 5.45 | 6.23 | 5.50 | 24 | 25 | 19 |
| 52–54 | 3.74 | 5.36 | 3.64 | 24 | 23 | 17 |
| 55–57 | 8.77 | 9.12 | 8.68 | 18 | 22 | 15 |
| 58–60 | 8.85 | 10.85 | 8.76 | 28 | 17 | 12 |

**The reporting (2017-05 to 2021-05) cut-offs**

| Months ahead | ARIMA (mm) | Seasonal-naive (mm) | Normal year (mm) | ARIMA beat Seasonal-naive | ARIMA beat Normal year | ARIMA beat both |
|---|---:|---:|---:|---:|---:|---:|
| 1–3 | 4.10 | 4.61 | 5.38 | 20 | 35 | 20 |
| 4–6 | 4.83 | 4.94 | 5.28 | 19 | 24 | 15 |
| 7–9 | 6.67 | 9.04 | 6.97 | 27 | 30 | 23 |
| 10–12 | 10.57 | 12.64 | 10.68 | 31 | 25 | 21 |
| 13–15 | 12.11 | 11.52 | 12.17 | 8 | 11 | 1 |
| 16–18 | 22.67 | 20.80 | 22.38 | 3 | 3 | 0 |
| 19–21 | 8.43 | 10.46 | 8.41 | 29 | 8 | 7 |
| 22–24 | 10.15 | 15.45 | 10.13 | 34 | 8 | 7 |
| 25–27 | 11.82 | 11.99 | 11.84 | 23 | 19 | 12 |
| 28–30 | 22.20 | 23.45 | 22.32 | 30 | 20 | 19 |
| 31–33 | 8.25 | 7.87 | 8.51 | 19 | 23 | 9 |
| 34–36 | 10.19 | 12.34 | 10.39 | 31 | 21 | 17 |
| 37–39 | 11.86 | 12.67 | 11.99 | 27 | 29 | 21 |
| 40–42 | 22.91 | 24.57 | 22.97 | 33 | 19 | 18 |
| 43–45 | 8.57 | 11.04 | 8.68 | 33 | 20 | 18 |
| 46–48 | 10.91 | 9.53 | 11.13 | 6 | 26 | 2 |
| 49–51 | 12.17 | 13.19 | 12.32 | 28 | 18 | 12 |
| 52–54 | 23.01 | 24.78 | 22.94 | 31 | 6 | 5 |
| 55–57 | 8.05 | 9.80 | 8.21 | 33 | 15 | 13 |
| 58–60 | 10.25 | 12.17 | 10.37 | 30 | 19 | 17 |

## The 2022 floods (an explanation only)

The reporting forecasts include the floods of 2022. This table repeats the reporting cut-offs' figures without the forecast months from 2022-07 on. Each cell: every month / without the flood months.

Months 1 to 12 are the same either way: no reporting forecast reaches 2022-07 that soon. From month 13 on, leaving the flood months out changes the average score of ARIMA from 13.3 to 7.3 mm, of Seasonal-naive from 14.5 to 6.6 mm and of Normal year from 13.4 to 7.4 mm. In those 16 blocks, ARIMA would beat both yardsticks in more districts in 5, in fewer in 10 and in as many in 1. Without them, the later blocks rest on fewer forecasts, down to 105 of 525, so those figures are less certain. The block that ends H (months 1 to 3) holds no flood month, so the floods do not explain H. This is an explanation only: H and every official figure use every month.

| Months ahead | Forecasts | ARIMA (mm) | Seasonal-naive (mm) | Normal year (mm) | ARIMA beat both | Band held |
|---|---:|---:|---:|---:|---:|---:|
| 1–3 | 525 / 525 | 4.10 / 4.10 | 4.61 / 4.61 | 5.38 / 5.38 | 20 / 20 | 97% / 97% |
| 4–6 | 525 / 525 | 4.83 / 4.83 | 4.94 / 4.94 | 5.28 / 5.28 | 15 / 15 | 95% / 95% |
| 7–9 | 525 / 525 | 6.67 / 6.67 | 9.04 / 9.04 | 6.97 / 6.97 | 23 / 23 | 89% / 89% |
| 10–12 | 525 / 525 | 10.57 / 10.57 | 12.64 / 12.64 | 10.68 / 10.68 | 21 / 21 | 73% / 73% |
| 13–15 | 525 / 455 | 12.11 / 5.56 | 11.52 / 5.06 | 12.17 / 5.77 | 1 / 11 | 90% / 97% |
| 16–18 | 525 / 420 | 22.67 / 5.49 | 20.80 / 4.74 | 22.38 / 5.51 | 0 / 13 | 78% / 93% |
| 19–21 | 525 / 420 | 8.43 / 6.64 | 10.46 / 8.41 | 8.41 / 6.59 | 7 / 9 | 86% / 91% |
| 22–24 | 525 / 420 | 10.15 / 10.47 | 15.45 / 15.84 | 10.13 / 10.36 | 7 / 9 | 75% / 72% |
| 25–27 | 525 / 350 | 11.82 / 5.54 | 11.99 / 3.83 | 11.84 / 5.49 | 12 / 3 | 90% / 97% |
| 28–30 | 525 / 315 | 22.20 / 5.49 | 23.45 / 4.69 | 22.32 / 5.45 | 19 / 0 | 79% / 93% |
| 31–33 | 525 / 315 | 8.25 / 6.42 | 7.87 / 4.96 | 8.51 / 6.64 | 9 / 2 | 86% / 89% |
| 34–36 | 525 / 315 | 10.19 / 10.81 | 12.34 / 11.24 | 10.39 / 11.11 | 17 / 18 | 74% / 69% |
| 37–39 | 525 / 245 | 11.86 / 5.62 | 12.67 / 3.70 | 11.99 / 5.90 | 21 / 8 | 88% / 98% |
| 40–42 | 525 / 210 | 22.91 / 5.65 | 24.57 / 4.92 | 22.97 / 5.72 | 18 / 4 | 71% / 90% |
| 43–45 | 525 / 210 | 8.57 / 7.01 | 11.04 / 8.78 | 8.68 / 7.04 | 18 / 10 | 86% / 90% |
| 46–48 | 525 / 210 | 10.91 / 12.39 | 9.53 / 7.64 | 11.13 / 12.65 | 2 / 2 | 70% / 58% |
| 49–51 | 525 / 140 | 12.17 / 6.58 | 13.19 / 3.64 | 12.32 / 6.88 | 12 / 1 | 88% / 98% |
| 52–54 | 525 / 105 | 23.01 / 6.00 | 24.78 / 2.48 | 22.94 / 5.95 | 5 / 0 | 72% / 91% |
| 55–57 | 525 / 105 | 8.05 / 5.38 | 9.80 / 6.97 | 8.21 / 5.41 | 13 / 11 | 88% / 95% |
| 58–60 | 525 / 105 | 10.25 / 11.90 | 12.17 / 8.32 | 10.37 / 11.97 | 17 / 4 | 73% / 54% |

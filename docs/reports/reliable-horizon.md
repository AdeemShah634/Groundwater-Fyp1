# The reliable horizon H

Written by `python -m scripts.run_pipeline` from the saved backtest results: do not edit it by hand. Values are groundwater stored in mm, each an average over a whole district at about 28 km resolution, not a measurement at a single well.

**H = 12 months.** H counts the forecast months, from month 1 on, that passed the rule below without a gap.

## In simple words

The monthly forecast was tested on the past, as if it had been made at each cut-off, 3 months ahead at a time. A block of 3 months counts as reliable only if ARIMA, the model shown, beat the simple guess (the same month of the year before, called Seasonal naive) in at least 18 of 35 districts, and its 80% range held the real value at least 70% of the time, in both groups of past tests. H ends before the first block that fails.

Months 1 to 12 were reliable on both groups of cut-offs, but months 13 to 15 were not: on the reporting cut-offs, ARIMA beat Seasonal naive in only 8 of 35 districts, where 18 are needed. 11 later blocks were reliable on both groups, but they do not count: H stops at the first block that is not. Taken one group at a time, 16 of 20 blocks passed on the choosing (2009-05 to 2012-05) cut-offs and 17 of 20 on the reporting (2017-05 to 2021-05) cut-offs.

## The rule

- The 60 forecast months are split into blocks of 3 (months 1–3, 4–6, …, 58–60).
- A block is reliable only if, on both groups of cut-offs, the choosing (2009-05 to 2012-05) and the reporting (2017-05 to 2021-05) ones, ARIMA:
  - (a) has a lower RMSE (the typical size of a miss in mm; large misses count more) than Seasonal naive in at least 18 of the 35 districts (a tie is no win); and
  - (b) has an 80% band that held the real value at least 70% of the time, all districts, cut-offs and months of the block counted together.
- H is the end of the last reliable block, counting from month 1 without a gap. H can be 0.
- A district's RMSE in a block comes from only 12 forecasts on the choosing cut-offs and 15 on the reporting ones, so the district counts move with chance.
- ARIMA's setting was chosen on the choosing cut-offs (Part 5), which if anything favours it there.

## Result per block

| Months ahead | Choosing: districts where ARIMA beat Seasonal naive (of 35) | Choosing: band held | Reporting: districts where ARIMA beat Seasonal naive (of 35) | Reporting: band held | Reliable |
|---|---:|---:|---:|---:|---|
| 1–3 | 32 | 91.4% | 20 | 97.3% | yes |
| 4–6 | 18 | 88.3% | 19 | 94.7% | yes |
| 7–9 | 18 | 97.9% | 27 | 89.1% | yes |
| 10–12 | 32 | 89.8% | 31 | 73.1% | yes |
| 13–15 | 20 | 95.2% | 8 | 89.9% | no (reporting) |
| 16–18 | 17 | 91.4% | 3 | 77.5% | no (choosing and reporting) |
| 19–21 | 20 | 98.8% | 29 | 86.3% | yes, but after a block that failed |
| 22–24 | 11 | 96.2% | 34 | 74.7% | no (choosing) |
| 25–27 | 28 | 100.0% | 23 | 89.7% | yes, but after a block that failed |
| 28–30 | 26 | 93.6% | 30 | 79.2% | yes, but after a block that failed |
| 31–33 | 18 | 96.7% | 19 | 85.7% | yes, but after a block that failed |
| 34–36 | 31 | 90.7% | 31 | 74.3% | yes, but after a block that failed |
| 37–39 | 23 | 97.4% | 27 | 88.0% | yes, but after a block that failed |
| 40–42 | 25 | 95.7% | 33 | 70.9% | yes, but after a block that failed |
| 43–45 | 14 | 92.9% | 33 | 85.9% | no (choosing) |
| 46–48 | 17 | 91.4% | 6 | 70.3% | no (choosing and reporting) |
| 49–51 | 24 | 99.3% | 28 | 88.2% | yes, but after a block that failed |
| 52–54 | 24 | 100.0% | 31 | 72.2% | yes, but after a block that failed |
| 55–57 | 18 | 92.1% | 33 | 87.6% | yes, but after a block that failed |
| 58–60 | 28 | 91.0% | 30 | 73.3% | yes, but after a block that failed |

## Errors per block

Part 5's score: each district's RMSE in the block, averaged over the districts (mm).

**The choosing (2009-05 to 2012-05) cut-offs**

| Months ahead | ARIMA (mm) | Seasonal naive (mm) | ARIMA beat Seasonal naive |
|---|---:|---:|---:|
| 1–3 | 6.97 | 9.56 | 32 |
| 4–6 | 6.98 | 7.10 | 18 |
| 7–9 | 7.10 | 8.19 | 18 |
| 10–12 | 8.98 | 13.47 | 32 |
| 13–15 | 6.96 | 7.47 | 20 |
| 16–18 | 5.66 | 5.56 | 17 |
| 19–21 | 7.08 | 8.13 | 20 |
| 22–24 | 7.27 | 5.83 | 11 |
| 25–27 | 4.72 | 6.68 | 28 |
| 28–30 | 4.90 | 6.98 | 26 |
| 31–33 | 7.60 | 7.95 | 18 |
| 34–36 | 9.04 | 12.71 | 31 |
| 37–39 | 6.24 | 8.65 | 23 |
| 40–42 | 4.81 | 6.90 | 25 |
| 43–45 | 8.27 | 7.21 | 14 |
| 46–48 | 8.37 | 8.50 | 17 |
| 49–51 | 5.45 | 6.23 | 24 |
| 52–54 | 3.74 | 5.36 | 24 |
| 55–57 | 8.77 | 9.12 | 18 |
| 58–60 | 8.85 | 10.85 | 28 |

**The reporting (2017-05 to 2021-05) cut-offs**

| Months ahead | ARIMA (mm) | Seasonal naive (mm) | ARIMA beat Seasonal naive |
|---|---:|---:|---:|
| 1–3 | 4.10 | 4.61 | 20 |
| 4–6 | 4.83 | 4.94 | 19 |
| 7–9 | 6.67 | 9.04 | 27 |
| 10–12 | 10.57 | 12.64 | 31 |
| 13–15 | 12.11 | 11.52 | 8 |
| 16–18 | 22.67 | 20.80 | 3 |
| 19–21 | 8.43 | 10.46 | 29 |
| 22–24 | 10.15 | 15.45 | 34 |
| 25–27 | 11.82 | 11.99 | 23 |
| 28–30 | 22.20 | 23.45 | 30 |
| 31–33 | 8.25 | 7.87 | 19 |
| 34–36 | 10.19 | 12.34 | 31 |
| 37–39 | 11.86 | 12.67 | 27 |
| 40–42 | 22.91 | 24.57 | 33 |
| 43–45 | 8.57 | 11.04 | 33 |
| 46–48 | 10.91 | 9.53 | 6 |
| 49–51 | 12.17 | 13.19 | 28 |
| 52–54 | 23.01 | 24.78 | 31 |
| 55–57 | 8.05 | 9.80 | 33 |
| 58–60 | 10.25 | 12.17 | 30 |

## The 2022 floods (an explanation only)

The reporting forecasts include the floods of 2022. This table repeats the reporting cut-offs' figures without the forecast months from 2022-07 on. Each cell: every month / without the flood months.

Months 1 to 12 are the same either way: no reporting forecast reaches 2022-07 that soon. From month 13 on, leaving the flood months out changes the average score of ARIMA from 13.3 to 7.3 mm and of Seasonal naive from 14.5 to 6.6 mm. In those 16 blocks, ARIMA would beat Seasonal naive in more districts in 2, in fewer in 13 and in as many in 1. Without them, the later blocks rest on fewer forecasts, down to 105 of 525, so those figures are less certain. The block that ends H (months 13 to 15) holds flood months: without them, ARIMA would beat Seasonal naive in 12 districts instead of 8 on the reporting cut-offs, and its band would hold the real value 96.9% of the time instead of 89.9%. This is an explanation only: H and every official figure use every month.

| Months ahead | Forecasts | ARIMA (mm) | Seasonal naive (mm) | ARIMA beat Seasonal naive | Band held |
|---|---:|---:|---:|---:|---:|
| 1–3 | 525 / 525 | 4.10 / 4.10 | 4.61 / 4.61 | 20 / 20 | 97.3% / 97.3% |
| 4–6 | 525 / 525 | 4.83 / 4.83 | 4.94 / 4.94 | 19 / 19 | 94.7% / 94.7% |
| 7–9 | 525 / 525 | 6.67 / 6.67 | 9.04 / 9.04 | 27 / 27 | 89.1% / 89.1% |
| 10–12 | 525 / 525 | 10.57 / 10.57 | 12.64 / 12.64 | 31 / 31 | 73.1% / 73.1% |
| 13–15 | 525 / 455 | 12.11 / 5.56 | 11.52 / 5.06 | 8 / 12 | 89.9% / 96.9% |
| 16–18 | 525 / 420 | 22.67 / 5.49 | 20.80 / 4.74 | 3 / 16 | 77.5% / 93.1% |
| 19–21 | 525 / 420 | 8.43 / 6.64 | 10.46 / 8.41 | 29 / 25 | 86.3% / 90.7% |
| 22–24 | 525 / 420 | 10.15 / 10.47 | 15.45 / 15.84 | 34 / 34 | 74.7% / 72.4% |
| 25–27 | 525 / 350 | 11.82 / 5.54 | 11.99 / 3.83 | 23 / 7 | 89.7% / 97.1% |
| 28–30 | 525 / 315 | 22.20 / 5.49 | 23.45 / 4.69 | 30 / 16 | 79.2% / 92.7% |
| 31–33 | 525 / 315 | 8.25 / 6.42 | 7.87 / 4.96 | 19 / 11 | 85.7% / 89.2% |
| 34–36 | 525 / 315 | 10.19 / 10.81 | 12.34 / 11.24 | 31 / 22 | 74.3% / 68.6% |
| 37–39 | 525 / 245 | 11.86 / 5.62 | 12.67 / 3.70 | 27 / 10 | 88.0% / 98.0% |
| 40–42 | 525 / 210 | 22.91 / 5.65 | 24.57 / 4.92 | 33 / 18 | 70.9% / 90.0% |
| 43–45 | 525 / 210 | 8.57 / 7.01 | 11.04 / 8.78 | 33 / 29 | 85.9% / 90.5% |
| 46–48 | 525 / 210 | 10.91 / 12.39 | 9.53 / 7.64 | 6 / 3 | 70.3% / 58.1% |
| 49–51 | 525 / 140 | 12.17 / 6.58 | 13.19 / 3.64 | 28 / 1 | 88.2% / 97.9% |
| 52–54 | 525 / 105 | 23.01 / 6.00 | 24.78 / 2.48 | 31 / 4 | 72.2% / 91.4% |
| 55–57 | 525 / 105 | 8.05 / 5.38 | 9.80 / 6.97 | 33 / 25 | 87.6% / 95.2% |
| 58–60 | 525 / 105 | 10.25 / 11.90 | 12.17 / 8.32 | 30 / 7 | 73.3% / 54.3% |

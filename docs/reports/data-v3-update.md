# Data refresh v3: GAUL codes and the newest months (step A4)

21 November 2026 · branch `data-v3` · **approved and merged into `main` on 21 November 2026** (with the
removal in section 8)

## In short

Four new months (June to September 2026) and a GAUL code for every district were added from a new Earth Engine
extraction. For February 2003 to May 2026 the new values agree with the verified v2 files to the 13th decimal place
(accepted as a match after checking that it changes no result). The model rule, fixed before any new result was
seen, keeps **ARIMA** as the model shown. The longer record changes the newest stress levels, the forecasts and the risk
ranking; the reasons are below. Everything ran on branch `data-v3` and in a separate database, `groundwater_v3`; `main`
and the dashboard still show the v2 data.

## 1. What was added

| Item | Before (v2) | After (v3) |
|---|---|---|
| Months | Feb 2003 – May 2026: 280 months, 9,800 rows per file | Feb 2003 – Sep 2026: 284 months, 9,940 rows per file |
| New months | — | Jun, Jul, Aug, Sep 2026 (140 rows per file) |
| GAUL codes | Empty (v2 files hold none) | 35, all different, the same in all three files |
| Completeness columns | None (v2 cannot prove the newest month is whole) | `days_in_data`, `pentads_in_data` in every row |
| Files in use | `data/raw/` (v2) | `data/raw/satellite_updates/2026-09/` (made by `scripts/update_satellite_data.py`, with `CHECKSUMS.txt` and `extraction.json`); v2 stays in `data/raw/` as the reference |
| Official Earth Engine script | `earthengine/extract_balochistan_gee.js` | `earthengine/extract_balochistan_gee_v3_latest.js` (same method; finds the newest whole month by itself) |

Earth Engine's newest images when the update ran: daily groundwater 2026-09-30, rainfall pentad 2026-09-26, so
September 2026 is the newest month that is whole in both datasets.

## 2. The checks (the update stops if any of them fails)

| Check | Result |
|---|---|
| The cleaning step's checks on the manual export (`data/incoming_v3/`) | Pass: v3 columns, no missing, invalid or incomplete value |
| Every month whole | Pass: `days_in_data` equals the days of the month in all 9,940 rows (28 to 31); `pentads_in_data` = 6 in every row |
| Values, Feb 2003 – May 2026, against v2 | 9,705 of 9,800 groundwater and 9,645 of 9,800 rainfall values bit-for-bit identical; the rest differ in the 13th decimal place (largest 2.3e-13 mm and 1.4e-14 mm); 0 differ by more than 0.01 mm. **Stopped and asked**; accepted as a match (21 Nov 2026) |
| Does that difference change any result? | No: no tied values; 0 of 9,800 percentiles, 0 stress levels, 0 floor flags and 0 trend labels change; slopes change by at most 4e-14 mm/year |
| Was it there before? | Yes: Part 7's check of 20 November printed its largest difference as 0.000000 mm (six decimals) at the same place, Gwadar 2004-07. The rounding is part of Earth Engine's arithmetic, not new |
| District names | Identical to v2 and to `core/config.py` |
| District shapes | Same number of points in every district; largest coordinate difference 1.4e-14 degrees (a millionth of a millimetre) |
| The update script's own download against the manual export | Same 9,940 rows per file; values differ by at most 2.3e-13 mm; identical day and pentad counts and GAUL codes; same shapes (1.4e-14 degrees) |
| GAUL codes | 35 filled, 35 different, one per district in every file, equal to the GeoJSON's |

## 3. Did the backtest change?

The cut-offs are the same (choosing 2009-05 to 2012-05, reporting 2017-05 to 2021-05) and every backtest forecast
ends by May 2026, so only the 13th-decimal differences could reach it.

| Model | Largest change of a backtest forecast | Forecasts changed by more than 0.01 mm |
|---|---|---|
| ARIMA | 0.0009 mm | 0 of 18,900 |
| Prophet | 0.46 mm | 300 of 18,900, all in Gwadar, at 5 cut-offs (2011-05 and 2018-05 to 2021-05) |
| Seasonal naive | 2.3e-13 mm | 0 of 18,900 |

The chosen settings are unchanged (ARIMA `(1,0,0)(0,1,1,12)`, Prophet `changepoint_prior_scale=0.01`). In the accuracy
table the largest changes are 0.04 mm of RMSE, 0.09 mm of MAE and 2.1 points of band coverage (one real value now on
the other side of a band's edge). Every district is won by the same model as before.

**Finding:** Prophet's fit is sensitive to tiny changes in its input in one district (Gwadar): a 13th-decimal change
moved its forecasts by up to 0.46 mm. ARIMA's moved by less than a thousandth of a millimetre. This is worth one sentence in
the final report's limitations.

## 4. The model rule (fixed 21 November 2026, before any new result was seen)

The score is Part 5's: a model's RMSE in each district over every forecast from a group of cut-offs, averaged over the
35 districts. The rule is `core/model_choice.rule_outcome`.

| Group of cut-offs | ARIMA | Prophet | Seasonal naive |
|---|---|---|---|
| Choosing (v2) | 7.540667 mm, 28 districts | 10.739521 mm, 0 | 9.110736 mm, 7 |
| Choosing (v3) | 7.540668 mm, 28 districts | 10.739980 mm, 0 | 9.110736 mm, 7 |
| Reporting (v2) | 14.233522 mm, 28 districts | 15.160400 mm, 6 | 15.587192 mm, 1 |
| Reporting (v3) | 14.233522 mm, 28 districts | 15.159974 mm, 6 | 15.587192 mm, 1 |

1. Choose: ARIMA (7.54 mm) beats Prophet (10.74 mm) on the choosing cut-offs.
2. Confirm: ARIMA (14.23 mm) also beats Prophet (15.16 mm) on the reporting cut-offs. Confirmed.
3. Seasonal naive is lower than both on neither group (9.11 against 7.54; 15.59 against 14.23).
4. **The winner is ARIMA: the model shown stays the same.** Nothing changes in `config.MODEL_SHOWN`, the API, the
   dashboard or the documents.

## 5. What changed in the results

### 5.1 The forecast

| | v2 | v3 |
|---|---|---|
| Trained until | May 2026 | Sep 2026 |
| Forecast months | Jun 2026 – May 2031 | Oct 2026 – Sep 2031 |
| ARIMA months under the district's lowest real value (`below_floor`) | 19 in 8 districts; largest 1.62 mm, median 0.41 mm | 156 in 32 districts; largest 8.23 mm, median 2.04 mm |
| Prophet `below_floor` months | 258 | 266 in 12 districts |

The forecasts now start from September 2026, when 30 of the 35 districts are on the floor, so ARIMA's seasonal pattern
dips under the lowest real values far more often. Every such month is flagged and never changed (decided on
14 November 2026); the dashboard marks them.

### 5.2 Trends (Sen's slope, Mann-Kendall)

| Measure | Largest slope change | Labels before → after | Labels that changed |
|---|---|---|---|
| Groundwater (seasonal test) | 0.028 mm/year (median 0.003) | 21 falling, 10 none, 4 rising → 22, 10, 3 | Kohlu: no trend → decreasing; Jaffarabad: increasing → no trend |
| Rainfall, whole years | 1.900 mm/year (median 0.233) | 28 none, 7 rising → 34, 1 | Dera Bugti, Jaffarabad, Kachhi, Lehri, Nasirabad, Sohbatpur: increasing → no trend |
| Rainfall, monthly (shown beside it) | 0.005 mm/year | 26 none, 9 rising → 25, 10 | Chaman, Killa Abdullah: no trend → increasing; Nasirabad: increasing → no trend |

Whole-year rainfall is counted in 12-month windows back from the newest month (decided in Part 4), so the
years now run October to September instead of June to May; that is why its slopes moved most. The corrected
groundwater test still finds 10 significant falls against 22 with the plain test, so the dashboard's caveat ("about
half as many") still holds.

### 5.3 Evidence test (Part 4)

| Test | v2: rho, p | v3: rho, p | Significant |
|---|---|---|---|
| 1. Groundwater slope vs tubewells per 100 km² | −0.447, 0.0071 | −0.463, 0.0051 | yes → yes |
| 1. The same without the 8 boundary-mismatch districts | −0.420, 0.0291 | −0.447, 0.0194 | yes → yes |
| 2. Groundwater slope vs population per km² | −0.105, 0.5465 | −0.116, 0.5086 | no → no |
| 3. Groundwater slope vs whole-year rainfall slope | 0.550, 0.0006 | 0.641, < 0.0001 | yes → yes |
| Rainfall slope from monthly totals (shown beside test 3) | 0.134, 0.4432 | 0.090, 0.6064 | no → no |
| Groundwater slope vs latitude | −0.855, < 0.0001 | −0.861, < 0.0001 | yes → yes |
| Tubewells vs latitude | 0.501, 0.0022 | 0.501, 0.0022 | yes → yes |
| Groundwater slope vs tubewells, latitude held fixed | −0.042, 0.8146 | −0.071, 0.6879 | no → no |

Every conclusion is the same. Test 3 is still significant, so the over-extraction sentence is still **not allowed**;
no report or screen uses it.

### 5.4 Stress levels

| | Severe | Critical | Moderate | Stable | On the floor |
|---|---|---|---|---|---|
| Newest month, v2 (May 2026) | 0 | 2 | 2 | 31 | 5 |
| Newest month, v3 (Sep 2026) | 1 | 27 | 2 | 5 | 30 |

September 2026 looks much drier, but **30 of the 35 districts are on the floor**, where the stress level is decided by
differences too small to mean anything; the map marks each with ▼. In the 9,800 past months, 145 stress levels
changed, all in June to September: each of those calendar months gained a 2026 value in its history (the reference
is the whole record). No floor flag changed. Forecast months: 90.8% Stable.

### 5.5 The composite risk index (top 10)

| Rank before (May 2026) | District | Composite | Rank after (Sep 2026) | District | Composite |
|---|---|---|---|---|---|
| =1 | Barkhan | 77.9 | 1 | Barkhan | 70.1 |
| =1 | Killa Abdullah | 77.9 | 2 | Killa Abdullah | 66.2 |
| 3 | Pishin | 76.5 | 3 | Pishin | 64.7 |
| 4 | Chaman | 70.1 | 4 | Kohlu | 62.7 |
| 5 | Nushki | 61.8 | 5 | Shaheed Sikandarabad | 62.3 |
| 6 | Kohlu | 61.3 | 6 | Ziarat | 59.8 |
| =7 | Duki | 60.8 | =7 | Loralai | 58.3 |
| =7 | Kharan | 60.8 | =7 | Quetta | 58.3 |
| 9 | Sherani | 60.3 | =9 | Nasirabad | 56.9 |
| =10 | Mastung | 58.8 | =9 | Sherani | 56.9 |

Entered the top 10: Loralai, Nasirabad, Quetta, Shaheed Sikandarabad, Ziarat. Left: Chaman, Duki, Kharan, Mastung,
Nushki. 30 of 35 districts moved; the largest move is 18 places (Nushki); the two rankings' composite scores
correlate at rho 0.747. The cause is mainly the **rainfall deficit**: "the latest 12 months" are now October 2025 to
September 2026, so they include this year's monsoon (largest change of a district's score: 69 points). The depletion
score moved by at most 8.8 points and the extraction score not at all (the PBS figures are unchanged). The method is
the same; the newest data changed. Four districts now tie for the highest rainfall deficit (Jaffarabad, Kohlu, Lasbela
and Panjgur: their latest 12 months sit at the 15.2nd percentile of their own 23 years, about the fourth-driest), so
they share the score 95.6 instead of one district scoring 100, as the project's rule for ties says: equal values get
equal scores.

## 6. Tests changed, and why

The tests that pinned figures of the v2 files now follow the files in use; each still fails if a count is wrong.

| Test | Was | Now |
|---|---|---|
| `test_config`: files in use | "v2 is in use, ends 2026-05" | "the update saved in A4 is in use, ends 2026-09; v2 ends 2026-05" |
| `test_db`: expected rows | 9,800 | districts × months in use (9,940); the two "expected …, found …" messages likewise |
| `test_db`: GAUL codes | "stay empty with v2 files" | empty with v2 files, all 35 with v3 files |
| `test_clean`: combined table | 9,800 rows; 35 unverified, 9,765 ok | rows in use; 35 unverified with v2, 0 with v3 (v3 files prove completeness) |
| `test_clean`: real district rows | GAUL code always empty | empty with v2; 35 different codes with v3 |
| `test_analysis`: whole-year windows | first 2004-05, last 2026-05 | worked out from the newest month (now 2004-09 to 2026-09; still 23 windows) |
| `test_forecast`, `test_stress` | 280 months | months in use |
| `test_evaluate`: cut-off message | "past the newest month 2026-05" | the newest month in use |
| `test_analysis`: sums worked out by hand | June-to-May years | whole 12-month windows back from the newest month, still worked out by hand (now October to September) |
| `test_analysis`: recorded results | Part 4's numbers only | Part 4's record for v2 and A4's record for v3 (section 5.3), chosen by the files in use |
| `test_clean`: the real files pass every check | expects v2 | v2 or v3, from the files in use |
| `test_db`, `test_risk_index`, `test_stress`, `test_evaluate`: dates | data to 2026-05; forecasts 2026-06 to 2031-05 | the newest month in use and the 60 months after it |
| `test_risk_index`: scores point the right way | the driest district scores exactly 100 | the worst district scores 100, and districts tied for worst share their average rank (four tie in the A4 data) |
| `test_update`: script settings | `extract_balochistan_gee.js` | `extract_balochistan_gee_v3_latest.js` |
| `test_model_choice` (new) | — | 4 tests of the model rule |

Result: all 392 tests pass on the v3 data (106 s), and the dead-code check (`vulture`) is clean. The first run had 15
failures, all tests that pinned v2 facts; each was fixed as listed above, never by loosening what it checks.

## 7. Database, files and a fresh rerun

- The update ran the pipeline into `groundwater_v3` (run 1, 175.9 s). The database the dashboard uses (`groundwater`)
  was not touched and still holds v2.
- `run_pipeline --fresh` then redid everything from `data/raw/` into `groundwater_v3` (run 2, 179.2 s): every result
  file came out byte-for-byte identical to run 1, except `data/processed/forecast_run.json`, which records the time of
  the run. The results are reproducible.
- Files changed on the branch: the saved update (`data/raw/satellite_updates/2026-09/`), the official script, the
  processed files, reports and figures that the pipeline remade, the code that names the script, the tests above,
  and the documents.

## 8. Proposed removal — needs the owner's "ok", because nothing is deleted without it

| Item | Where | Why it is dead | Evidence |
|---|---|---|---|
| The old official script | `earthengine/extract_balochistan_gee.js` | Replaced by `extract_balochistan_gee_v3_latest.js`, the same method plus the automatic newest month | No code, test or current document names it any more (only the historical logs in `docs/PROCESS.md`, `docs/parts/` and `docs/learn/`, which stay as history); the script-settings test now reads the new script. It remains in Git's history and on `main` until the merge |

## 9. What merging will do (only after the owner's OK)

1. Delete the old script if the owner says "ok" to section 8, then run the tests.
2. Merge `data-v3` into `main` and push.
3. Rebuild the dashboard's database (`groundwater`) from the merged files with `python -m scripts.run_pipeline` (the
   forecasts are current, so about 30 seconds); the dashboard then shows data to September 2026 and the GAUL codes.
4. Ask before removing the side database `groundwater_v3`.

Until then `main`, the database `groundwater` and the dashboard stay on v2.

## 10. Notes for review

- September 2026's 27 Critical districts are mostly floor months, where the level is uncertain; the map marks them.
- The risk ranking's top 10 changed because the rainfall deficit's 12 months now include the 2026 monsoon; the method
  did not change.
- Prophet reacted to a 13th-decimal input change in one district (up to 0.46 mm); ARIMA did not.
- ARIMA's forecasts now fall under the districts' lowest values in 156 months (up to 8.23 mm); all are flagged.

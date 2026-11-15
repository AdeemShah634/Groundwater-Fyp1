# Part 06 — Stress levels & composite risk index
Completed: 16 November 2026 · Supervisor meeting: not yet held for Part 6

## Goal

Objective 2 (the map's groundwater stress levels) and Objective 4 (a composite risk index that ranks the districts by
depletion urgency), with a sensitivity check and static FYP-I figures. Everything is computed once and stored in the
database; later parts only read it.

## What was built

| File | Purpose |
|---|---|
| `core/stress.py` | Percentile of each month among the same district's real values for the same calendar month; stress level; `on_floor` flag; the check of whether a forecast's 80% band crosses a level; the stress report and its two maps (`python -m core.stress`) |
| `core/risk_index.py` | Three component scores (percent ranks), composite score, rank, sensitivity check; the risk-index report and its two charts (`python -m core.risk_index`) |
| `core/config.py` | Stress bands, names and colours; risk weights, the double weight and the top-10 size; rounding of composite scores; map sizes, the lines over the two worst levels, the risk map's blue ramp |
| `core/plots.py` | District maps drawn from the boundary shapes with shapely and matplotlib (no new library), the forecast small maps, the risk map, the ranking bars |
| `core/db.py` | Tables `stress_monthly` (11,900 rows) and `risk_index` (35 rows), rebuilt with every other table by `python -m core.db`, with row-count checks |
| `core/evaluate.py` | `floor_facts` now uses `stress.on_floor`, so the floor rule exists in one place |
| `tests/test_stress.py`, `tests/test_risk_index.py` | 48 tests: band edges, the formula by hand, the floor rule, ties, the sensitivity check, the reports and charts |
| `tests/test_db.py` | The new tables: counts, a fresh calculation, rejected duplicates, a refused load keeps the old rows |
| `docs/reports/part-06-stress-levels.md`, `docs/reports/part-06-risk-index.md` | The two reports, made by the code |
| `docs/figures/part-06-*.png` | Four figures: stress map May 2026, stress each May 2026–2031, ranking, risk map |

## How to run it

```powershell
.\.venv\Scripts\python.exe -m core.stress
.\.venv\Scripts\python.exe -m core.risk_index
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
```

The two report commands take about 5 and 2 seconds. The database rebuild stores both tables.

## Results

**Stress levels.**

| Item | Result |
|---|---|
| Rows | 9,800 real months + 2,100 ARIMA forecast months = 11,900 |
| May 2026 | 0 Severe, 2 Critical (Chagai, Nushki), 2 Moderate (Chaman, Killa Abdullah), 31 Stable |
| On the floor, May 2026 | 5 districts (Chagai, Jaffarabad, Jhal Magsi, Nasirabad, Sohbatpur); 4 of them Stable |
| On the floor, whole record | 2,454 of 9,800 real months (25.0%), all 35 districts: 727 Severe, 837 Critical, 355 Moderate, 535 Stable (21.8%) |
| Share of months per level over the record | The same in every district: Severe 8.6%, Critical 12.9%, Moderate 8.6%, Stable 70.0% |
| Forecast, year 1 | 5.0% Severe, 0.2% Critical, 1.0% Moderate, 93.8% Stable; 80% band crosses a level in 93.6% of months |
| Forecast, years 2–5 | 99.8% Stable; middle percentile 65–66; band crosses a level in 97.9–98.1% of months |
| Forecasts under the floor | 19 ARIMA months; each Severe, percentile 0 |

**Composite risk index (as of May 2026).**

| Item | Result |
|---|---|
| Ranked 10 or better (11 districts) | 1 Barkhan and 1 Killa Abdullah (77.9), 3 Pishin (76.5), 4 Chaman (70.1), 5 Nushki (61.8), 6 Kohlu (61.3), 7 Duki and 7 Kharan (60.8), 9 Sherani (60.3), 10 Mastung and 10 Washuk (58.8) |
| Least urgent | 35 Jhal Magsi (21.6) |
| Ties | Five groups share a rank: ranks 1, 7, 10, 12 and 21 |
| Sensitivity check | Depletion doubled: 7 of the 11 stay; rainfall deficit doubled: 9; extraction doubled: 8. Largest move of any district 10–12 places |
| Rainfall deficit score | Only 13 different values across 35 districts (each latest 12-month total is compared with 23 years) |
| Extraction wording | Part 4's rule is not met, so "consistent with over-extraction" is not used |

## Decisions and why

| Decision | Reason | Alternative considered |
|---|---|---|
| Keep the stress formula unchanged; flag `on_floor` (Syed, 16 November 2026) | A quarter of real months sit within 0.5 mm of the district's lowest value, where the percentile ranks differences far below the forecast error; flag, never change, as for `below_floor` | Round values before ranking (changes the settled method) |
| `on_floor` reuses `FLOOR_MARGIN_MM` = 0.5 mm and includes values under the lowest | No new threshold; a forecast under the floor is on it too | A new margin |
| Score = percent rank, (rank − 1) / 34 × 100, ties averaged | The worst district scores 100 and the best 0; any common percentile formula gives the same ranking (a test checks this) | `percentileofscore(kind="mean")` |
| Extraction = mean of the two percent ranks, not ranked again | CLAUDE.md's wording | Rank the mean again |
| Composite rounded to 9 decimals before ranking | Five groups of districts are equal on paper; the computer's last digit split two of them by chance, one on the top-10 boundary | Exact fractions (harder to explain) |
| Tied districts share the better rank | Standard competition ranking; the top group then holds 11 districts | Break ties by name |
| Forecast months compared with the real record only | CLAUDE.md: reference period = full record | Include forecasts in the history |
| Stress and risk rows computed inside `python -m core.db` | They take a second, and a rebuild must restore every table | Separate result files, as for forecasts |
| Two reports, one per objective | Each module has one job and one report | One combined report |
| Colours unchanged; lines over Critical and Severe, a triangle for the floor | The fixed colours failed a colour-blindness check (brown against red ΔE 4.2), but colours are a settled decision | Change the colours (Syed's decision; see Suggestions) |
| Part 5's horizon-year rule imported only inside the stress report | It lives in `evaluate.py`, which loads Prophet; the database rebuild must stay quick | Copy the one-line rule |

## Tests

317 tests pass. 48 are new in `tests/test_stress.py` and `tests/test_risk_index.py`, 8 new in `tests/test_db.py`, and two older
database tests adjusted (they now leave out the oldest row, so the load is refused by the database's row count rather
than earlier by the rainfall deficit). Checks include: the band edges exactly as CLAUDE.md states them; every real
percentile recounted by plain Python; forecasts compared with real values only; the floor rule; scores and ranks
recomputed in exact fractions; the ranking unchanged under another percentile formula; the sensitivity check on a
worked example; both reports byte-identical to a fresh run; wording rules; every chart has a title, axis labels with
units and the source line.

## Limitations

- A stress level compares a district only with itself; it cannot say which district holds less water.
- The record grows: each new month changes the percentiles of past months.
- On the floor, levels are decided by sub-millimetre differences (flagged, not changed). What the floor is remains an
  inference: NASA states no lower limit.
- Forecast stress is almost all Stable because ARIMA stays near each district's usual level and cannot foresee a
  drought; its 80% band crosses a level in 94–98% of forecast months.
- Percent ranks keep order, not size; the index is relative to these 35 districts; equal weights are a choice.
- The rainfall deficit score is coarse (13 values) and moves every month with the 12-month window.
- The depletion score uses the slope, not its significance; the floor may make slopes understate a decline.
- Demand figures are 2023/2024 snapshots; per-km² figures are approximate in the 8 boundary-mismatch districts;
  Sohbatpur's tubewells are estimated; Lehri and Sibi share PBS figures.
- The fixed stress colours are hard to tell apart for red-blind readers (Severe against Critical).

## Demo script (5 minutes max)

1. Open `docs/figures/part-06-stress-map-latest.png`: May 2026, Chagai and Nushki Critical (with lines), Chaman and
   Killa Abdullah Moderate; the triangles show 5 districts on the floor, 4 of them green.
2. Explain the floor in one sentence: those months are within 0.5 mm of the lowest value ever recorded, so the
   flag marks them instead of trusting the colour.
3. Open `part-06-stress-maps-forecast.png`: the forecast years are all green. Say why: ARIMA returns to the usual
   level and cannot see droughts; the band crosses a level in 98% of months.
4. Open `part-06-risk-ranking.png`: Barkhan and Killa Abdullah share rank 1; each bar shows its three parts.
5. Show the sensitivity table in `docs/reports/part-06-risk-index.md`: 7 to 9 of the top 11 stay when any one part
   counts double.
6. Run `.\.venv\Scripts\python.exe -m core.risk_index` (2 seconds) to show the report is made by the code.

## Connections

| Uses from earlier parts | Provides to later parts |
|---|---|
| Part 1: cleaned monthly groundwater and rainfall | Part 7: two more steps for `run_pipeline.py` (`core.stress`, `core.risk_index`; the tables are rebuilt by `core.db`) |
| Part 2: database and the rebuild in one transaction | Part 8: `stress_monthly` and `risk_index` for the API, with `on_floor`, colours and labels in `config.py` |
| Part 3: tubewells and population per km² | Part 9: stress map by month, with the floor triangle and the forecast caveats |
| Part 4: Sen's slopes, rainfall deficit, evidence rule | Part 10: ranking view and component parts |
| Part 5: ARIMA forecasts, `MODEL_SHOWN`, `below_floor`, `FLOOR_MARGIN_MM`, horizon years | Part 11: district PDF: level, flag, rank and the wording rule |

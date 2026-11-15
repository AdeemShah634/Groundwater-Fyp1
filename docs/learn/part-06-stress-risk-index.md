# Part 06 — explained simply

## The idea in one paragraph (with an everyday analogy)

Part 6 answers two questions. **"Is this district low on groundwater right now, compared with its own past?"** is the
stress level, shown on the map. **"Which districts need attention first?"** is the risk index, a ranking. Think of a
school. A stress level is like telling a student "this is one of your two worst test results ever": it compares the
student only with themselves. The risk index is like a class ranking that combines three subjects (how fast
groundwater is falling, how dry the last year was, and how many tubewells and people there are), so it compares
students with each other.

## New words

| Word | Plain meaning |
|---|---|
| Percentile | Where a value sits among other values, from 0 (lowest) to 100 (highest). Percentile 10 means about 10% of the values are lower. |
| Stress level | A name for a percentile band: Severe (below 10), Critical (10 to below 20), Moderate (20 to 30), Stable (above 30). |
| Same calendar month | Mays are compared only with other Mays, because groundwater rises and falls with the seasons. |
| The floor | The lowest level a district's groundwater keeps returning to. Months within 0.5 mm of it are "on the floor". |
| Flag | A yes/no marker stored next to a value. It warns the reader; it never changes the value. |
| Percent rank | A district's place among the 35, turned into a score: the worst gets 100, the best gets 0. |
| Composite score | The average of the three scores. Higher means more urgent. |
| Rank | The place in the list: 1 is the most urgent. Districts with the same score share a rank. |
| Sensitivity check | Doing the ranking again with one part counted double, to see whether the top districts change. |
| 80% band | The forecast's range: the real value should fall inside it 8 times out of 10. |
| Hatch | Lines drawn over a colour on a map, so the meaning does not depend on colour alone. |

## Walk through the code

**`core/stress.py`**: works out stress levels and writes the stress report.
- `stats.percentileofscore(histories[key], group.to_numpy(), kind=config.STRESS_PERCENTILE_KIND)`: finds where each
  value sits among the same district's real values for the same calendar month. `kind="mean"` counts a tie as half.
- `bands = [percentiles < 10, percentiles < 20, percentiles <= 30]` (the limits come from `config.py`): picks the
  first band a percentile fits; anything above 30 is Stable. Note that 30 itself is Moderate, exactly as CLAUDE.md says.
- `values - district_ids.map(lowest) <= config.FLOOR_MARGIN_MM`: the floor rule. True when a value is within 0.5 mm of
  the district's lowest real value, or under it.
- `shown = forecasts[forecasts["model"] == config.MODEL_SHOWN]`: forecast months use ARIMA only, the model the
  supervisor approved.

**`core/risk_index.py`**: works out the risk index and writes its report.
- `(values.rank(method="average") - 1) / (len(values) - 1) * 100`: the percent rank. The worst district gets 100.
- `percent_rank(-slope)`: the minus sign makes a faster fall (a more negative slope) count as worse.
- `(percent_rank(tubewells) + percent_rank(people)) / 2`: extraction pressure is the average of two ranks.
- `weighted.round(config.RISK_SCORE_DECIMALS)`: rounds the composite to 9 decimal places, so two districts that are
  equal on paper are not split by a tiny computer rounding error.
- `{**config.RISK_WEIGHTS, component: config.SENSITIVITY_WEIGHT}`: the sensitivity check gives one part weight 2.

**`core/db.py`**: two new tables, `stress_monthly` and `risk_index`. `python -m core.db` rebuilds them with all the
others, inside one all-or-nothing transaction, and checks their row counts (11,900 and 35).

**`core/plots.py`**: draws the maps from the district boundary shapes. `set_aspect(1 / cos(latitude))` keeps the
shapes true, because a degree of longitude is shorter than a degree of latitude away from the equator.

## What happens when you run it

1. `python -m core.stress` reads the cleaned data and the saved forecasts.
2. For every district and month it finds the percentile, the stress level and the floor flag: 11,900 rows.
3. For each forecast month it also checks both ends of the 80% band: do they fall in different levels?
4. It draws two maps and writes `docs/reports/part-06-stress-levels.md`.
5. `python -m core.risk_index` works out the three scores, the composite, the rank and the sensitivity check, draws
   the ranking chart and the risk map, and writes `docs/reports/part-06-risk-index.md`.
6. `python -m core.db` stores both tables in the database, where the website will read them later.

## Try it yourself

1. **Read the sensitivity check.** In `docs/reports/part-06-risk-index.md`, find which districts leave the top group
   when rainfall counts double. Then find them in `docs/figures/part-06-risk-ranking.png` and see which coloured part
   of their bar is small. Nothing to undo: this only reads files.
2. **Look at one district's map colour.** Open `docs/reports/part-06-stress-levels.md` and find Chagai in the May 2026
   table: percentile, level and "on the floor". Then find it on the map. Nothing to undo.
3. **See the tie problem yourself.** In the terminal run
   `.\.venv\Scripts\python.exe -c "print(0.1 + 0.2 + 0.3, 0.3 + 0.2 + 0.1)"`. The two sums differ in the last digit,
   although they are equal on paper. That is why composite scores are rounded before ranking. Nothing to undo.

## Questions my supervisor might ask

- **Why compare a district only with itself?** Districts hold very different amounts of water, so comparing mm
  across districts is unfair. The percentile says whether a district is unusually low for itself, as drought
  indicators do.
- **What is the floor and why flag it?** Many districts keep returning to the same lowest level. Months on that
  level differ by less than half a millimetre, but the percentile still ranks them, so the same storage can be
  "Severe" one year and "Stable" another. We flag those months instead of trusting the colour; the value is never
  changed. That was my decision on 16 November 2026.
- **Why are the forecast maps all green?** ARIMA's forecast stays near each district's usual level and cannot foresee
  a drought, because rainfall is not an input. Its 80% band crosses into another level in about 98% of forecast
  months, so a forecast level means "about usual, very uncertain".
- **How is the risk index calculated?** Three parts, each a score from 0 to 100 by rank among the 35 districts:
  how fast groundwater is falling, how dry the last 12 months were, and tubewells plus people per km². The composite
  is their plain average, and rank 1 is the most urgent.
- **Is the ranking reliable?** It is fairly stable: with any one part counted double, 7 to 9 of the 11 top districts
  stay on top. But it shows order, not size, and five pairs or groups of districts are exactly tied.
- **Does it prove over-extraction?** No. The extraction part counts tubewells and people, not pumping. Part 4's test
  did not meet our rule, so we do not even say "consistent with over-extraction".
- **Why lines on the map?** The colours set in our plan fail a colour-blindness check for Severe against Critical, so
  the two worst levels also carry lines, and the tables give every level in words.

# Part 04 — explained simply

## The idea in one paragraph
Think of each district's groundwater as a savings account. Rainfall is like deposits, and tubewells are like withdrawals. Part 4 asks three things for all 35 accounts. Is the balance really falling, or only going up and down with the seasons? Was the last year short of deposits? And do the accounts with more withdrawal cards lose money faster? The honest answer to the last question is: yes, they tend to, but accounts with weaker growth in deposits also lose money faster, and nearly all the falling accounts are at northern branches. So this test alone cannot say which is the reason. Saying so plainly is the result, not a failure.

## New words

| Word | Plain meaning |
|---|---|
| Trend | The long-term direction of a series, ignoring the ups and downs |
| Sen's slope | The typical change per year. Compare many pairs of years and take the middle value, so one odd year cannot pull it around |
| Mann-Kendall test | Counts how often later values are higher than earlier ones, to see whether a series really rises or falls |
| Seasonal (test) | Compares Septembers only with Septembers, and so on, so the normal yearly cycle is not mistaken for a trend |
| p-value | How likely a pattern this strong would be by pure chance |
| Significant | A p-value below 0.05. It means "probably not chance". It does not mean "large", and it does not say why |
| Correlation | Whether two things go up and down together |
| Spearman correlation (rho) | A correlation that uses rank order. It runs from -1 to +1: do two lists put the districts in the same order? |
| Negative rho | When one goes up, the other goes down |
| Percentile | Where a value sits among others. Percentile 30 means it is higher than about 30% of them |
| Rainfall deficit | How dry the latest 12 months were compared with the same 12 months in other years |
| Robustness check | Repeating a test with something changed, to see if the answer holds |
| Latitude | How far north a place is, in degrees |
| Held fixed | Comparing only things that are alike in one way, so that way cannot explain the result. For example, comparing only districts at similar north-south positions |
| Log scale | A chart axis where each step multiplies (1, 10, 100). Useful when values run from very small to very large |
| GRACE footprint | The size of area the GRACE satellites can really tell apart, about 300 km across |

## Walk through the code

### `core/analysis.py`
Purpose: all of Part 4's calculations, and the report. It has no database code, so it can be tested on its own.
- `monthly_matrix` makes a table with one row per district and one column per month. A missing month keeps its empty column, so later months never slide into the wrong calendar month.
- `pymannkendall.seasonal_test(values, period=config.MONTHS_PER_YEAR, ...)` is the trend test. `period` tells it that 12 values make one year, so its slope is per year.
- `twelve_month_totals` adds rainfall into 12-month windows counted back from the newest month: June to May. February to May 2003 cannot fill a window, so they are left out.
- `stats.percentileofscore(..., kind="mean")` gives the rainfall deficit percentile, using the same formula CLAUDE.md gives for stress levels.
- `stats.spearmanr(first, second)` is the evidence test.
- `holding_fixed_row` is the geography check. It uses a standard formula to ask if tubewells and groundwater still go together among districts at similar latitudes.
- `over_extraction_wording_allowed` is the honesty rule in code. The sentence is allowed only if test 1 is significant and negative, and whole-year rainfall is not significant. Nobody can use the sentence by hand when the numbers do not support it.

### `core/plots.py`
Purpose: draws the charts and does no calculating. `district_scatter` draws one point per district. The 8 districts with uncertain boundaries are orange squares. `name_points` writes each district's name where it covers nothing else.

### `core/db.py`
Purpose: stores the results. `trends` has one row per district per measure, and `evidence_tests` has one row per test. Inside `load_database`, `analysis.build_trend_rows` calculates the trends, so a rebuild restores them. `load_problems` then compares what was stored with what was calculated, and refuses to finish if they differ.

### `tests/test_analysis.py`
Purpose: proves the numbers are right.
- `seasonal_test_by_hand` recalculates each slope and p-value in plain Python from the CSV, sharing no code with the library, for every district.
- `test_steady_change_gives_exactly_that_slope_per_year_not_per_month` feeds in a made-up rise of exactly 3 mm a year, and the answer must be 3.
- `test_over_extraction_wording_rule` tries every combination of results against the honesty rule.
- `test_results_recorded_for_the_current_data` holds today's numbers, so an accidental change to the method fails at once.

## What happens when you run it
When you run `python -m core.analysis`:
1. It reads the cleaned monthly data, the demand figures and the map.
2. It runs a trend test for each district on groundwater and on both rainfall measures.
3. It runs the Spearman tests and the geography check.
4. It works out the rainfall deficit.
5. It draws five charts into `docs/figures/` and writes `docs/reports/part-04-trends.md`. The rule picks the conclusion from the numbers.

When you run `python -m core.db`:
1. It rebuilds every table inside one all-or-nothing transaction.
2. It calculates the trends and tests again and stores them.
3. It compares stored values with calculated ones before keeping anything.

## Try it yourself
These are safe. Run them from `C:\MyProject_Water` in PowerShell.

1. **See the five fastest-falling districts:**
   ```powershell
   docker compose exec db psql -U groundwater -d groundwater -c "SELECT d.name, ROUND(t.sen_slope_mm_per_year::numeric, 3) AS mm_per_year, t.trend FROM trends t JOIN districts d USING (district_id) WHERE t.variable = 'groundwater' ORDER BY t.sen_slope_mm_per_year LIMIT 5;"
   ```
   This only reads, so there is nothing to undo.
2. **Prove the analysis always gives the same answer:** run `.\.venv\Scripts\python.exe -m core.analysis`, then `git status`. Git shows no changed files, because the report and charts came out identical.
3. **See a rule protect the data:**
   ```powershell
   docker compose exec db psql -U groundwater -d groundwater -c "INSERT INTO trends VALUES (1, 'groundwater', 0, 1, 'no trend');"
   ```
   The database refuses, because Awaran (district 1) already has a groundwater trend. Nothing is added, so there is nothing to undo.

## Questions my supervisor might ask

**What did Part 4 find about groundwater?**
With the Seasonal Mann-Kendall test, 21 districts show a significant fall, 4 a significant rise and 10 no significant trend. The fastest fall is Sherani, about 1 mm of stored water a year. The falls are mostly in the north. These are small numbers compared with the year-to-year swings.

**Why are there two counts, 21 and 10?**
CLAUDE.md names the Seasonal test, so that is the main result. But it treats the 12 months as separate evidence, and groundwater changes slowly, so neighbouring months are nearly the same measurement. That makes it overconfident. The same library has a corrected version, which leaves about 10. I report both and treat the lower count as the safer reading.

**What is Sen's slope, and why not draw a straight line through the data?**
It compares many pairs of the same calendar month across years and takes the middle change per year. A single flood year, like 2022, cannot pull the answer around as it could with an ordinary straight-line fit.

**Was the last year unusually dry?**
No. Against its own history, the driest district was Panjgur at percentile 32.6, and only 5 of 35 districts were below the middle of their own record.

**What did the evidence test find?**
Tubewells: rho -0.45, p 0.007, significant. It holds without the 8 districts with uncertain boundaries, at rho -0.42, p 0.029. Population: rho -0.11, p 0.55, not significant. Whole-year rainfall: rho +0.55, p below 0.001, significant.

**So does this prove over-extraction?**
No, and my report does not claim it. The project's rule allows the over-extraction sentence only if tubewells match and rainfall does not. Rainfall also matches, so the rule does not allow it. I can only say that districts with more tubewells tend to be losing groundwater faster, and that this test cannot separate that from rainfall.

**Why two rainfall measures? Did you pick the one you liked?**
The project's instructions did not say how to calculate the rainfall slope, and the two ways give opposite answers. I show both. Whole-year totals decide, because they count all the rain, while the monthly slope mostly reflects dry months. I chose after seeing both results, and I say so in the report. The whole-year choice is the one that goes against the simple claim, so it is the cautious one.

**But rainfall did not fall anywhere. How can rainfall match?**
Rainfall did not fall significantly in any district. The match is about comparing districts: the districts where rainfall grew least tend to be the ones losing the most groundwater. Also, the model uses weather data as an input, so some of this link is built in.

**What is the geography check, and why did you add it?**
Groundwater trends follow a north-south line very closely, rho -0.86, and tubewells are denser in the north, rho +0.50. When I compare districts at similar north-south positions, the tubewell link almost disappears, rho -0.04, p 0.81. So tubewells may really matter in the north, or something else about the north may be the reason. This test cannot tell. An examiner could easily ask this, so it is better to show it myself.

**Can this data really see individual districts?**
Only partly, and that is the most important limit. GRACE can really tell apart areas of about 300 km, and its series are only meaningful over about 200,000 km². Our largest district is about 44,500 km². So differences between districts come largely from the computer model, which also has no pumping built into it.

**Then why use it at all?**
It is the only free record covering all of Balochistan every month since 2003. It is useful for the broad picture and for comparing regions, as long as I say clearly what it cannot do. Measured well records would be the right way to check it, if they can be obtained.

**How do you know your calculations are right?**
I recalculated every district's slope and p-value in plain Python, separately from the library, and they match. I also broke the code on purpose in 10 ways on a temporary copy, and the tests caught all 10.

**What are the weaknesses?**
The model has no pumping in it. Districts are smaller than GRACE can separate. Neighbouring districts are not independent, so the p-values look stronger than they should. Tubewell and population figures are single snapshots from 2023 and 2024. The rainfall measure was chosen after seeing the results, which is why both are shown.

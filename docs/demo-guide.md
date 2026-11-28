# Demo guide — FYP-I

What to start, what to click, in what order, and what to say. The demo takes **15 minutes**, then questions.
The screenshots were taken on 28 November 2026, with the data to September 2026. The figures quoted below are the
ones on those screens; if the data are ever updated, read the new figures from the screens instead.

## Demo-day checklist

1. Open **Docker Desktop** and wait until it says **Engine running**.
2. Double-click **`C:\MyProject_Water\stop_full.bat`**. It stops the complete project (its data stays) so only the
   FYP-I version runs.
3. Double-click **`C:\MyProject_Water_FYP1\start_fyp1.bat`**. The black window starts the FYP-I database, the API
   and the website, and opens the browser at **http://localhost:4174** (about 10–20 seconds).
   **Keep the black window open** during the demo.
4. Open only the **FYP-I folder** in any editor. Show the FYP-I GitHub repository if asked.

Check before you begin: four tabs (Overview, Dataset Explorer, Model comparison, About), and the Overview's last card
says **Data to Sep 2026**. The dashboard needs no internet; only the API's documentation page (`/docs`) does.

**After the demo:** double-click `stop_fyp1.bat`, then `start_full.bat`.

---

## The demo, step by step

### 0:00–1:00 · Start

**Say:** "This is the FYP-I version of our project. It joins satellite groundwater, rainfall and water-demand data
for Balochistan into one district-wise dataset, and tests forecasts of groundwater 1 to 5 years ahead. It runs on
this laptop: a database in Docker, a small web service (API) in Python, and a React website."

### 1:00–3:00 · Overview

![Overview](figures/demo/demo-01-overview.png)

**Point at** the five cards, the headline, the study area and the two lists. **Say:**
- "We cover **35 districts**. Balochistan has 42, but the 7 newest have no public boundaries yet."
- "**284 months**, February 2003 to September 2026, for every dataset."
- "**Three datasets**: groundwater storage from NASA's GLDAS model, which has GRACE satellite data built in;
  CHIRPS rainfall; and population and tubewells from the Pakistan Bureau of Statistics."
- "**Two forecasting models** are compared: ARIMA and Prophet."
- Headline: "**34 of 35 districts** have stored less groundwater over the last 12 months than their own long-term
  average for the same 12 months. Only Lasbela has not."
- "This drawing shows the 35 districts (FAO GAUL 2024). The interactive map belongs to FYP-II."
- "These are our three FYP-I deliverables, each linked to its page, and this is the FYP-II scope from our proposal."

### 3:00–7:00 · Dataset Explorer (module 1)

**Click** the **Dataset Explorer** tab, then choose **Quetta** in the list.

![Dataset Explorer, Quetta](figures/demo/demo-02-dataset-quetta.png)

**Say:**
- "Quetta's newest month has **492.1 mm** of stored water. The last 12 months are **6.7 mm below** its long-term
  average. Since 2003 it has fallen by about **0.27 mm a year** (Sen's slope), and the test says that fall is
  significant."
- "The dark line is the real record, the magenta line the trend. The dotted line is the **floor**: the lowest value
  Quetta has ever had. The small triangles are months on the floor. Quetta is on its floor right now."
- "The grey stripe is July 2017 to May 2018, between the two GRACE missions, when the values come from NASA's
  model alone."
- "Below, monthly rainfall: it comes in short bursts, and storage rises after the wet years."

**Scroll down** to the two cards.

![Demand and data quality](figures/demo/demo-03-dataset-demand-quality.png)

**Say:**
- "Demand: **2,595,492 people** in 2023 and **2,190 tubewells** in 2024, also per km². **84.8%** of the tubewells are
  owned individually, not jointly or by cooperatives. These are single snapshots, not yearly series."
- "Data quality: 284 months, nothing missing, nothing flagged by the cleaning step, 57 months on the floor."

![All districts](figures/demo/demo-04-dataset-table.png)

**Say:** "All 35 districts in one table." **Click** the heading **Trend (mm/year)** to sort, then type a name in
the search box. **Say:** "And anyone can download the cleaned dataset" — **point at** the two download buttons at
the top of the page.

### 7:00–12:00 · Model Comparison & Validation (module 2)

**Click** the **Model comparison** tab.

![Summary and test](figures/demo/demo-05-models-summary.png)

**Say:**
- Card 1: "**ARIMA's typical error was 30% lower than Prophet's** on the first test period and **6% lower** on the
  second."
- Card 2: "**Validated** means tested on years the model never saw. We pretended it was, say, May 2009, made a
  5-year forecast from the months before only, and compared it with what really happened: from 9 such cut-off
  dates, in all 35 districts."
- Card 3: "**The honest limit.** ARIMA's 80% range held the real value in 79–89% of months, about 8 times in 10, as
  it should. But beyond the first months the forecast moves toward a normal year, because no model can know
  future rain: the typical error is about 5 mm in year 1 and 16 mm in year 2."
- "How the test works: train on the months before a cut-off, forecast the next 5 years, compare. **2009–2012** set
  up the models, **2017–2021** gave the final score: never the same months."

![The four methods](figures/demo/demo-06-models-tables.png)

**Say:**
- "Four methods: ARIMA, Prophet, and two **simple guesses**, 'same as last year' and 'normal year'. A real model
  must beat them."
- "On the final test period ARIMA has the lowest typical error, **14.23 mm**, and wins **19 of 35 districts**."
- Be open about this: "On the first period the normal-year guess was slightly better than ARIMA (7.33 against
  7.54 mm). So ARIMA's lead rests on the final test, and we say the range matters more than the line."

![Errors and ranges by year](figures/demo/demo-07-models-charts.png)

**Say:** "Left: after year 1 all four methods are close. Right: ARIMA's 80% range stays near the promised 80%;
Prophet's drops to about 70%, and the normal year's to about 50%."

![Past forecasts](figures/demo/demo-08-past-forecasts.png)

**Say:** "A real test: the forecasts made in **May 2017** for Quetta, beside what really happened. In 2018 both
forecasts expected the usual spring rise, but storage stayed low that year: a forecast cannot know a dry year in
advance. That is why the range matters." **Click**
**May 2019** and **May 2021**. **Say:** "In May 2017 Prophet missed a little less than ARIMA in Quetta, 9.5 against
11.0 mm: single cases differ, and the score over all districts and cut-offs is what counts."

![ARIMA's 5-year forecast](figures/demo/demo-09-five-year-forecast.png)

**Say:** "ARIMA's forecast from September 2026, five years ahead, with its 80% range. **The range is what matters:**
beyond the first months the line moves toward a normal year."

### 12:00–14:00 · About & data sources

**Click** the **About** tab.

![About](figures/demo/demo-10-about.png)

**Say:**
- "The five sources, each with a link: this is the dataset discovery."
- "From satellite to forecast: Google Earth Engine averages the satellite data per district and month; Python checks
  every value and stores it in PostgreSQL with PostGIS; ARIMA and Prophet forecast and are tested. 'Visualize', the
  GIS dashboard, is FYP-II."
- "Three tiers: this React website only asks the API; the FastAPI service only reads saved results; the database
  runs in Docker."
- "And the limitations": read them out.

### 14:00–15:00 · Close

**Say:** "FYP-I gives a cleaned, checked dataset for 35 districts and validated forecasts with an honest limit.
FYP-II adds the interactive district risk map, the composite risk index with PDF reports, and the tested, deployed
system." Show the GitHub repository if asked. Optional, with internet: **http://127.0.0.1:8001/docs**, the API's
automatic documentation.

---

## Questions examiners are likely to ask

| Question | Short answer |
|---|---|
| What does GRACE measure? | Tiny changes in Earth's gravity as water moves. NASA's GLDAS model combines them with weather data to estimate the water stored underground in each cell of about 28 km. |
| What does "mm of stored water" mean? | The amount of water, as the height it would reach if spread over the ground. It is **not** the depth to the water table. |
| Why satellite data, not wells? | The satellite data cover every district every month in the same way. Each value is an average over the whole district, not a well measurement, and the screens say so. |
| Why 35 districts, not 42? | The 7 newest districts have no public boundaries yet (FAO GAUL 2024). |
| How was the data cleaned? | Every district and month was checked: nothing missing, no duplicates, no part-months (too few satellite images or rain totals), values in a sensible range. Problems are flagged, never silently fixed. |
| What are ARIMA and Prophet? | Two statistical forecasting methods. ARIMA learns how each month follows the months before and the same month a year before; Prophet fits a trend plus a yearly pattern. |
| The proposal named Prophet. Why is ARIMA shown? | A fixed rule decided: the lower error on the first test period, confirmed on the second. ARIMA won both, and our supervisor approved the change. We say openly that both scores were known when the rule was applied. |
| What does "validated" mean here? | Tested on years the model never saw (a rolling-origin backtest), from 9 cut-off dates in all 35 districts. |
| How do you know there was no cheating (data leakage)? | Settings were chosen only on the 2009–2012 cut-offs, whose forecasts end in May 2017; accuracy is reported only on the 2017–2021 cut-offs, whose forecasts start in June 2017. A check in the code stops the run if they ever overlap. |
| What is RMSE? | The typical size of a forecast's miss, in mm; big misses count more. |
| What is the 80% range? | The forecast's promise that the real value falls inside the band 8 times in 10. We checked it: ARIMA's held 79–89% of the time. |
| Why does the forecast look like a normal year after a few months? | It cannot know future rain, floods or droughts, so it moves toward the usual seasonal level. A stricter test in our reports (the reliable horizon H) found that not even months 1–3 beat both simple guesses in enough districts on the first test period. |
| The normal-year guess is almost as good. Is ARIMA useful? | In a dry region, 1–5 years ahead, the usual level is very hard to beat, because rain drives the changes. ARIMA scored better on the final test, won the most districts, and its 80% range holds as promised; the normal year's range holds only about half the time. |
| Is the trend test reliable? | The plain test is overconfident, because neighbouring months are nearly the same measurement; a corrected test finds about half as many significant falls. The Dataset Explorer says so beside the trend labels. |
| What is the floor? | Many districts return to the same lowest level and stay there (Quetta: 57 of 284 months). We flag months on the floor and forecasts below it; values are never changed. NASA states no lower limit, so what the floor is remains a question. |
| Do tubewells cause the depletion? | We cannot say "cause". Our evidence test did not even allow "consistent with over-extraction": rainfall shows a matching pattern, and the tubewell link almost disappears when latitude is held fixed. We describe patterns only. |
| Is this AI? | No. ARIMA and Prophet are statistical forecasting methods. |
| How is new data added? | One command downloads the newest whole months from Google Earth Engine, checks them, saves them in a new folder (old data are never changed) and reruns everything. |
| Why PostgreSQL, PostGIS, FastAPI, React and Docker? | PostGIS stores district shapes and data together; FastAPI serves saved results quickly; React builds the pages; Docker runs the same database on any computer. |
| What comes in FYP-II? | From the proposal: the interactive GIS dashboard with the district risk map, the composite risk index with exportable PDF reports, and the fully tested, deployed system with the final report. |

---

## What the two files do

- **`start_fyp1.bat`**: starts the database container (`gw-fyp1-db`, port 5433) and waits until it is ready; builds
  the database from the raw files if it does not hold the newest results (a few minutes, once); builds the website;
  starts the API (port 8001) and the website (port 4174); opens the browser. Ctrl+C in its window stops the API and
  the website.
- **`stop_fyp1.bat`**: stops the API and the website, then removes the database container. The data stay in the
  volume `gw-fyp1_db_data`, so the next start takes seconds.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Docker could not start the database" in the black window | Open Docker Desktop, wait for "Engine running", double-click `start_fyp1.bat` again |
| "The Python environment is missing" | Only on a new computer: run the two commands the window shows, then start again |
| The page says "The dashboard cannot reach its data server" | The black window was closed: double-click `start_fyp1.bat` again, then press **Try again** |
| "already running on port 8001" or "4174" | Another copy is running; the start file uses it. That is fine |
| The `/docs` page looks blank | No internet: that page loads its look online. The dashboard itself works offline |
| The first start on another computer is slow | It installs the website's libraries and builds the database once (a few minutes) |

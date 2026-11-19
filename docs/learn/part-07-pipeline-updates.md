# Part 07 — explained simply

## The idea in one paragraph (with an everyday analogy)

Before Part 7, rebuilding the project was like cooking a big meal from seven separate recipe cards: you had to
remember every card and use them in the right order. Part 7 writes **one master card** that runs the seven
recipes in order, times each one, and writes a line in a kitchen diary saying when the meal was made and how it
went. Part 7 also adds a **shopping trip**: one command asks Google Earth Engine whether fresh satellite months
have arrived. If they have, it buys a whole new basket (every month again, never mixed with the old basket),
checks it, compares it with the basket in use, puts it on a new shelf, and cooks the meal again. In Part 7 the
shopping trip was only tried as a check (`--check`): the project keeps using the verified data that ends in May 2026.
The check also solved a small mystery. The first download differed slightly from our data because it averaged with
5 km squares, while our verified data had used each satellite product's own square size. With the same squares, every
past month now matches exactly.

## New words

| Word | Plain meaning |
|---|---|
| Pipeline | A fixed chain of steps where each step uses what the step before it made. |
| Run log (`pipeline_runs`) | A diary table in the database: one line per run, with start, finish, newest data month, success or failure, and notes. |
| `--fresh` | An option added to the command. It redoes every step, including the 3-4 minute forecast refit. |
| Google Earth Engine | Google's free online service that holds the NASA and CHIRPS satellite data and can do the averaging on Google's computers. |
| Earth Engine Python library (`earthengine-api`) | The package that lets our Python code send requests to Earth Engine. |
| Cloud project | A named space in a Google account that Earth Engine work belongs to. It is free for non-commercial use. |
| Sign-in key | The permission saved on the laptop after signing in once in the browser. It stays outside the project and never reaches GitHub. |
| Pentad | A 5-day rainfall total. CHIRPS has 6 per month; the last one starts on day 26. |
| Pixel size (scale) | The size of the squares Earth Engine uses when it averages a picture over a district. Our data uses 27,830 m for groundwater and 5,566 m for rainfall, each product's own size. |
| Whole month | A month for which every daily groundwater image and all 6 rainfall pentads exist. |
| Staging folder | A temporary folder where a download is checked before it is kept. |
| Subprocess | Starting another Python program from inside one, as if typing its command. |
| Timeout | A time limit after which a program stops waiting and reports a problem. |
| Stand-in | A pretend version of something (here, Earth Engine) used in tests, so tests need no internet. |

## Walk through the code

**`scripts/run_pipeline.py`** — the one command.
- `pipeline_steps(...)` is the master card: a list of seven (description, function) pairs, in order: clean (Part 1),
  demand (Part 3), trends (Part 4), forecasts (Part 5), stress levels and risk index (Part 6), database (Part 2).
- `run_steps(...)` goes down the list, starts a stopwatch before each step, and prints "Step 4 done in 245.0 s".
- `db.check_connection(...)` runs first, so a stopped database is reported in seconds, not after the forecasts.
- `except Exception` → `record_failure(...)`: if a step breaks, the diary gets a "failed" line saying which step and why,
  and the error is shown.
- `step_forecasts(fresh)` passes `--fresh` on as `force=True`, so the models are refitted even if nothing changed.

**`core/config.py`** — which satellite files are used.
- `newest_saved_update(...)` looks in `data/raw/satellite_updates/` for folders named like `2026-08` and returns the newest.
- `SATELLITE_DIR = newest_saved_update(...) or RAW_DIR` means: use the newest saved update, or the v2 files if none exists.
- `LAST_MONTH` is the folder's name for an update, or `2026-05` for the v2 files.
- `env_setting(...)` reads a setting such as `EE_PROJECT` from `.env`.

**`core/clean.py`** — whole months only.
- `check_usable(combined)` stops with the month's name if any value is flagged `incomplete`, `missing` or `invalid`.
- `ensure_checksums(..., create_if_missing=False)` makes sure a saved update still matches the fingerprints written when it was saved.

**`core/db.py`** — the diary.
- `pipeline_runs` lives in its own `run_log` group of tables, so the rebuild (which drops and remakes every other
  table) keeps it.
- Inside `load_database`, `insert_run(...)` writes the "success" line in the same all-or-nothing transaction as the data,
  so the diary can never claim data the tables do not hold.
- `new_engine(...)` gives every connection a 5-second time limit. Part 7 found that on Windows a connection to a stopped
  database otherwise waits forever.

**`scripts/update_satellite_data.py`** — the shopping trip.
- `newest_complete_month(...)` works out the newest month that is whole in both datasets.
- `fetch_monthly(...)` asks Earth Engine for the averages one year at a time, three requests at once, using the same
  method as `earthengine/extract_balochistan_gee.js`.
- `SOURCES` holds each dataset's name, band and pixel size (`"scale"`): 27,830 m for groundwater, 5,566 m for rainfall,
  the sizes that reproduce our verified data exactly.
- `check_set(...)` runs the cleaning step's own checks on the download.
- `compare_set(...)` measures how different the download is from the files in use.
- `save_update(...)` copies the checked download into its own new folder and writes its fingerprints last.

## What happens when you run it

1. `python -m scripts.run_pipeline --fresh` checks the database can be reached.
2. Step 1 checks the raw files' fingerprints, cleans them, and stops if any month is not whole.
3. Step 2 runs the demand script exactly as it is.
4. Steps 3 to 6 write the trend, accuracy, stress and risk reports and their charts. Step 4 refits the forecasts.
5. Step 7 rebuilds every table in one transaction and writes the diary line.
6. The same data gave byte-for-byte the same results: only the forecast run's time and one new report row changed.

## Try it yourself

1. **A normal run.** `.\.venv\Scripts\python.exe -m scripts.run_pipeline` — step 4 now says "saved results kept",
   because nothing the forecasts use has changed. Nothing to undo: the outputs come out the same, and the diary
   gets one more line.
2. **A stopped database.** `docker compose stop`, then run the pipeline: it stops within seconds and tells you to open
   Docker Desktop. Undo: `docker compose up -d --wait`.
3. **Read the diary.** `.\.venv\Scripts\python.exe -c "from core import db; print(db.read_pipeline_runs(db.get_engine().connect()))"`
   shows every run. Nothing to undo.

## Questions my supervisor might ask

- **Why one command?** So the whole system can be rebuilt the same way every time, by anyone, without remembering
  the order of seven steps. The database can always be rebuilt from the raw files.
- **What does `--fresh` do?** It redoes everything from `data/raw/`, including the slow forecast refit. Without it, the
  refit is skipped when the data, settings and forecasting code have not changed.
- **How does new satellite data get in?** `python -m scripts.update_satellite_data` asks Earth Engine for the newest
  whole month. If it is newer than ours, it downloads a complete new copy, checks it, compares it with the copy in
  use, saves it in its own folder, and runs the pipeline on it.
- **Why download every month again instead of only the new ones?** The raw files must never change, and mixing two
  downloads is not allowed. A full copy keeps all months from one download and lets us compare old and new.
- **What if the newest month is only half finished?** The update never downloads it. If such a month ever reaches the
  pipeline, the pipeline stops and names it, because a half month of rain would look like a drought.
- **How do you know a download is correct?** The check compares every past month with our verified data. At first
  they differed a little, because the download used 5 km squares. We found that our data had used each product's own
  square size (27,830 m and 5,566 m), switched to those, and now all 9,800 past values of both measures match exactly.
- **Did you update the data?** No, on purpose. We only checked, because a real update changes every result.
  The project stays on the verified data ending May 2026 until we decide to move.
- **Where is the "data last updated" date?** In the `pipeline_runs` table: the newest successful run's
  `data_last_month` and `finished_at`. The dashboard will read it in Part 9.

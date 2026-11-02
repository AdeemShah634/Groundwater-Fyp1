# Part 01 — explained simply

## The idea in one paragraph
Imagine a shop receiving deliveries before selling anything. A checker counts every box, compares it with the order, seals the originals, and puts a label on anything doubtful. Nothing gets repaired in secret. Part 1 does this for your data: it checks the raw files, combines groundwater and rainfall into one table, labels anything doubtful, and writes down what it found.

## New words

| Word | Plain meaning |
|---|---|
| Raw data | The original files, which are never edited |
| Cleaning | Checking data and labelling problems so it is ready to use. Here, no value was changed |
| Validation | Checking that data matches what we expected |
| Flag | A label on a row, such as `ok` or `missing` |
| Checksum | A saved fingerprint that later shows whether a file changed |
| Constant | A fixed value, such as the first month, kept in one place |
| Module | One Python file that other files can use |
| Function | A named block of code that does one job |
| Test | Code that checks other code gives the right result |
| Vectorised | pandas handles a whole column at once, instead of one row at a time |
| GRACE gap | The 11 months between the GRACE and GRACE-FO satellite missions |
| Assimilation | Blending satellite measurements into a computer model of water |
| v2 and v3 | Two versions of your data export; v3 has extra completeness columns |
| GeoJSON | A text file format for map shapes |
| Valid shape | A boundary with no broken geometry, such as a line crossing itself |

## Walk through the code

### `core/config.py`
Purpose: the one place for every fixed value.
- `DISTRICT_NAMES` lists the 35 names in alphabetical order, so Awaran is district 1 and Ziarat is 35.
- `FIRST_MONTH` and `LAST_MONTH` give the coverage period.
- `GRACE_GAP_FIRST_MONTH` and `GRACE_GAP_LAST_MONTH` give the gap. If your supervisor gives different months, this is the one place to change.

### `core/clean.py`
Purpose: checks the data and builds the final table.
- `ensure_checksums` creates the fingerprints the first time, and later stops if a raw file changed.
- `validate_monthly` stops if columns, names or months are wrong.
- `build_flags` labels each row but never changes its number.
- `build_combined` joins groundwater and rainfall, and adds `district_id` and `grace_gap`.
- `validate_boundaries` checks that the 35 shapes are valid and sit inside Balochistan.

### `tests/test_clean.py`
Purpose: proves that the checks work.
- `test_wrong_district_name_is_rejected` changes "Quetta" to "Queta" and expects an error.
- `test_checksums_catch_any_change` changes a file and expects an error.
- `test_saved_values_are_the_exact_raw_text` proves that no number changed.

### The eight columns in `combined_monthly.csv`

| Column | Meaning |
|---|---|
| `district_id` | District number, 1 to 35 |
| `district` | District name |
| `month` | Month, such as 2003-02 |
| `gws_mm` | Groundwater storage in mm of stored water, not depth to water |
| `rain_mm` | Rainfall total for the month in mm |
| `grace_gap` | 1 if the month is between the two missions, otherwise 0 |
| `gws_flag` | Quality label for groundwater |
| `rain_flag` | Quality label for rainfall |

## What happens when you run it
1. Python compares all 9 raw files with their saved fingerprints.
2. It loads the groundwater and rainfall files.
3. It checks columns, names, duplicates and months.
4. It checks the map and the PBS totals.
5. It labels each row and combines the two tables.
6. It writes the combined table and the report.

Any structure problem stops the run with a clear message, so it never carries on using bad data.

## Try it yourself
These are safe. Ask Claude to run them if you prefer.
1. **Run the cleaning again:** run `.\.venv\Scripts\python.exe -m core.clean`. It only recreates the same output. Run `git status` afterwards, and it should show nothing changed.
2. **Run the tests:** run `.\.venv\Scripts\python.exe -m pytest -q`. You should see 26 passed. Nothing to undo.
3. **Look at the table:** open `data/processed/combined_monthly.csv` in Excel, but close it without saving. If you save by accident, run `git restore data/processed/combined_monthly.csv`.

## Questions my supervisor might ask

**What did cleaning change in the data?**
No satellite value changed. We checked the structure and added labels. A test compares every saved number with the raw text.

**Why 9,800 rows?**
35 districts times 280 months, from February 2003 to May 2026.

**What is the GRACE gap, and why mark it?**
For 11 months, from July 2017 to May 2018, neither mission was supplying data. We mark them so results for those months can be treated with care.

**Where did those months come from?**
NASA's GLDAS-2 README does not name them. They come from a published review by Humphrey, Rodell and Eicker. That the values come from the model alone is our inference.

**Why is May 2026 flagged?**
Our v2 files cannot prove a month is complete, and the newest month carries the most risk. The flag means unproven, not wrong.

**Are there outliers?**
The largest groundwater jumps are about 72 mm, in August 2022. We kept them and reported them, because nothing shows they are errors.

**What is the data's biggest limitation?**
Each value is an average over a whole district at about 28 km, so it is not a well measurement.

**How do you know your checks work?**
We wrote tests that feed in deliberately broken data, and each one confirms the check catches it.

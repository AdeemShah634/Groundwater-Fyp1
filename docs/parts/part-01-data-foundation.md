# Part 01 — Data foundation (35 districts)
Completed: 2 November 2026 · Supervisor meeting: not yet recorded

## Goal
Turn the raw satellite files into one validated district-by-month table, record fingerprints of all raw files, and report data quality. This serves Objective 1 and the FYP-I cleaned dataset deliverable.

## What was built

| File | Purpose |
|---|---|
| `core/config.py` | Every constant: paths, 35 district names, dates, GRACE gap months, flags, limits |
| `core/clean.py` | Fingerprints, validation, flags, the combined table and the report |
| `tests/test_clean.py` | 26 tests using made-up broken data and the real files |
| `pytest.ini` | Tells `pytest` where the tests and project are |
| `data/raw/CHECKSUMS.txt` | SHA-256 fingerprints of the 9 raw files |
| `data/processed/combined_monthly.csv` | The cleaned 9,800-row table |
| `docs/reports/part-01-data-quality.md` | Check results, flag counts and limitations |

## How to run it
Run from the project root:
```powershell
.\.venv\Scripts\python.exe -m core.clean
.\.venv\Scripts\python.exe -m pytest -q
```

## Results
Full results are in `docs/reports/part-01-data-quality.md`.

| Measure | Result |
|---|---|
| Rows | 9,800 (35 districts × 280 months, February 2003 to May 2026) |
| Empty values | 0 |
| Groundwater range | 344.7 to 617.3 mm of stored water |
| Rainfall range | 0.4 to 286.1 mm per month |
| `grace_gap` rows | 385 (July 2017 to May 2018 × 35 districts) |
| `unverified_completeness` rows | 35 in each flag column (May 2026) |
| Exact match to raw values | Yes, compared as text |

| Dead-code check | Result |
|---|---|
| 1. `vulture` | Clean on `core/`, `scripts/` and `tests/`, also at confidence 60; `api/` does not exist yet |
| 2. Imports and leftovers | None in new code; `core/clean.py` uses logging, not `print()` |
| 3. Unused files | None |
| 4. Unused dependencies | None; pandas and shapely are imported, pytest and vulture are run as tools |
| 5. Duplicated logic | None; constants are in `core/config.py`. The script's existing name handling belongs to Part 3 and differs in purpose |
| 6. Obsolete references | None in new files |

## Decisions and why
See the Decisions table in the Part 01 entry of `docs/PROCESS.md`.

### How each kind of problem is handled

| Problem | Action |
|---|---|
| Wrong columns, wrong district names, duplicates, absent months, mixed v2 and v3 | Stop with a clear error |
| Changed, missing or unrecorded raw file | Stop with a clear error |
| Invalid shape or coordinates outside Balochistan | Stop with a clear error |
| PBS totals or row counts differ | Stop with a clear error |
| Empty value | Keep the row, flag `missing` |
| Negative value | Keep the row and value, flag `invalid` |
| Month below the completeness limit (v3 only) | Keep the row and value, flag `incomplete` |
| Newest month in v2 | Keep the row and value, flag `unverified_completeness` |

## Tests
26 tests pass. They use deliberately broken data to prove each check fires: wrong columns, wrong names, duplicates, absent months, mixed versions, changed raw files, self-crossing shapes, wrong coordinates and wrong totals. They also check the real files, including an exact text comparison of every saved value against the raw files.

## Limitations
- Completeness cannot be proven with v2 files. May 2026 is flagged, and older months are assumed complete on the basis recorded in CLAUDE.md.
- NASA's GLDAS-2 README does not name the gap months. They come from a published review. That values in those months are model-only is an inference.
- Shorter GRACE missing months during 2011-2017 are not marked.
- `02_extract_earthengine_30plus.js` is not in the project.
- `LAST_MONTH` is fixed in `core/config.py`, so newer data needs that value updated. Part 7 handles updates.
- Every value is a district average at about 28 km resolution, not a single-well measurement.

## Demo script (5 minutes max)
1. Run `.\.venv\Scripts\python.exe -m core.clean` and show the 9,800 rows message.
2. Open `data/processed/combined_monthly.csv` and explain the eight columns.
3. Open `docs/reports/part-01-data-quality.md` and show the checks, flags and limitations.
4. Run `.\.venv\Scripts\python.exe -m pytest -q` and show 26 passed.
5. Explain the GRACE gap decision and ask the supervisor to confirm the months.

## Connections
- **Uses from earlier parts:** folders, Python environment and raw data from Part 0.
- **Provides to later parts:** `combined_monthly.csv` and validated boundaries for the database in Part 2, and the constants and flags for all later parts.

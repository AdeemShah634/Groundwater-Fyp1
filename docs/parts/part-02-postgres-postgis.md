# Part 02 — PostgreSQL + PostGIS in Docker
Completed: 2 November 2026 · Supervisor meeting: not yet recorded

## Goal
Move the cleaned data and the district boundaries from files into a database that later parts can query quickly. This is the data layer of the three-tier architecture in the proposal, and it supports Objectives 1 and 2.

## What was built

| File | Purpose |
|---|---|
| `docker-compose.yml` | Runs PostgreSQL 17.5 with PostGIS 3.5.2, reachable only from this laptop, with data kept in a named volume |
| `.env.example` | Template for the settings; the real `.env` holds the generated password and is ignored by Git |
| `core/db.py` | The only database code: table definitions, loading, the load check and reads |
| `core/clean.py` (changed) | Adds `to_multipolygon`, `build_district_rows`, `split_combined` and `district_ids` to prepare rows for loading |
| `core/config.py` (changed) | Adds the database and map-shape constants |
| `requirements.txt` (changed) | Adds SQLAlchemy, psycopg and GeoAlchemy2 |
| `tests/test_db.py` | 21 tests against a separate test database |
| `tests/test_clean.py` (changed) | 5 more tests for preparing rows |

### Tables created

| Table | One row per | Rows | Columns |
|---|---|---|---|
| `districts` | district | 35 | `district_id` (primary key), `name`, `gaul_code`, `area_km2`, `geom`, `geom_simplified` |
| `groundwater_monthly` | district × month | 9,800 | `district_id`, `month`, `gws_mm`, `grace_gap`, `quality_flag` |
| `rainfall_monthly` | district × month | 9,800 | `district_id`, `month`, `rain_mm`, `quality_flag` |

Indexes: primary keys on all three tables, `(district_id, month)` on both monthly tables through those primary keys, and a GIST index on `districts.geom`.

## How to run it
Run from the project root, with Docker Desktop running. The first command needs a `.env` file, created from `.env.example`.
```powershell
docker compose up -d --wait
.\.venv\Scripts\python.exe -m core.db
.\.venv\Scripts\python.exe -m pytest -q
```

## Results

| Measure | Result |
|---|---|
| Districts | 35, all valid MultiPolygon shapes in EPSG:4326 |
| `groundwater_monthly` rows | 9,800 (range 344.7 to 617.3 mm of stored water) |
| `rainfall_monthly` rows | 9,800 (range 0.4 to 286.1 mm per month) |
| `grace_gap` = 1 | 385 rows |
| Flags in `groundwater_monthly` | 9,765 `ok`, 35 `unverified_completeness` |
| Stored values against the CSV text | Exactly identical in both tables |
| `gaul_code` | Empty for all 35 districts |
| Total area from PostGIS | 346,003.5 km² |
| Simplified boundaries | 158 KB against a 300 KB target; full detail is 608 KB |
| Largest area change from simplifying | 0.19% (Nushki) |
| Load time | 1.4 seconds |
| Stop and restart of the container | All rows still present |
| Single district-month lookup | Uses the `groundwater_monthly_pkey` index, shown by `EXPLAIN` |
| Tests | 52 passed (26 from Part 1, 26 new) |

| Dead-code check | Result |
|---|---|
| 1. `vulture` | Clean on `core/`, `scripts/` and `tests/`, also at confidence 60; `api/` does not exist yet |
| 2. Imports and leftovers | No unused imports, commented-out code, `print()` lines or `TODO`s in new code |
| 3. Unused files | None |
| 4. Unused dependencies | None. SQLAlchemy and GeoAlchemy2 are imported; psycopg is not imported directly because SQLAlchemy loads it through `postgresql+psycopg` in `DATABASE_URL` |
| 5. Duplicated logic | SQL exists only in `core/db.py`. Area is calculated in two places, recorded under Limitations and in `PROGRESS.md` for Part 3 |
| 6. Obsolete references | None in new files |

### How the simplification tolerance was chosen
Each value was measured on the real shapes in the database. Overlap is the total area where neighbouring simplified districts cross each other. This was a one-off measurement, so the overlap figure is not recalculated on each load.

| Tolerance (degrees) | Size (KB) | Largest area change | Points | Overlap (km²) |
|---:|---:|---:|---:|---:|
| 0.0005 | 205 | 0.19% | 11,722 | 2.7 |
| **0.001 (chosen)** | **158** | **0.19%** | **9,033** | **10.1** |
| 0.002 | 106 | 0.19% | 6,041 | 43.5 |
| 0.003 | 84 | 0.73% | 4,768 | 86.4 |
| 0.005 | 60 | 1.04% | 3,384 | 148.9 |
| 0.01 | 38 | 2.26% | 2,109 | 352.0 |
| Full detail | 608 | 0% | 34,908 | Not measured |

## Decisions and why
"Syed" means Syed Adeem Shah chose it directly. "Claude, in approved plan" means Claude proposed it and Syed approved the plan containing it. "Claude, during build" means it was not in the plan, and Syed was told when it was done.

| Decision | Decided by | Reason | Alternative considered |
|---|---|---|---|
| Approve the Part 2 plan | Syed | Required before building | Change the plan |
| Leave `gaul_code` empty with v2 files | Syed | v2 files contain no codes, and no calculation needs them. The loader fills the column if v3 files are used | Export all three v3 files first |
| Create only the 3 tables this part fills | Claude, in approved plan | The other 9 tables belong to later parts, and empty tables would be dead code | Create all 12 now |
| Read `.env` with a few lines of plain Python | Claude, in approved plan | `python-dotenv` is not in section 4 | Ask to add `python-dotenv` |
| Use a separate test database | Claude, in approved plan | Tests rebuild tables and must never touch the real data | Test against the real database |
| Rebuild everything in one transaction | Claude, in approved plan | A failed load leaves the previous data exactly as it was | Load in separate steps |
| Check the load before keeping it | Claude, in approved plan | Counts, shapes, area and every stored value are compared before the transaction is saved | Trust the insert |
| Add a `geom_simplified` column | Claude, in approved plan | Section 7b asks to store the simplified version once; section 10's main columns do not name it | Simplify on each request |
| Use `postgis/postgis:17-3.5` | Claude, during build | A fixed version behaves the same on every computer | A moving `latest` version |
| Allow connections only from `127.0.0.1` | Claude, during build | Other computers on the network have no reason to reach the database | Open to the whole network |
| Add a real `DATABASE_URL` environment variable as an override of `.env` | Claude, during build | A fresh copy can be tested and the later API container can be configured without a `.env` file | Read only the file |
| Use tolerance 0.001 degrees instead of the first value, 0.005 | Claude, during build | Measured: it meets the size target with about 15 times less overlap | Keep 0.005 (60 KB) |
| Stop a load if a district's area changes by more than 0.5% | Claude, during build | Protects the map if the tolerance is changed later | No limit |

## Tests
52 tests pass. The 21 database tests load the real project files into `groundwater_test`. They check row counts, alphabetical ids, shape validity and type, total area, simplified size and area change, indexes, and first-of-month dates. Stored values are compared against the CSV using Python's `csv` reader, which shares no code with the loader. Deliberately wrong writes prove the database rejects an unknown district and a duplicate district-month. An empty value is stored as NULL with its flag kept. A shortened CSV proves a failed load keeps the old data. A second load gives the same result. The other 5 new tests check shape conversion, GAUL handling and the table split without a database.

The database tests need the container running and fail with a connection error if it is not.

## Limitations
- `gaul_code` is empty for all 35 districts because v2 files contain no codes.
- PostGIS measures area on an ellipsoid (an accurate Earth shape) and gives 346,003.5 km². `prepare_demand_data.py` uses a sphere and gives 346,509.8 km², the source of the 346,510 km² figure in CLAUDE.md. The sphere figures are 0.08% to 0.20% larger per district. Part 3 must state which is used for per-km² figures.
- Each district is simplified on its own, so neighbouring borders no longer match exactly. Overlap totals about 10 km² out of about 346,000 km². This copy is for the website map only. Areas use the full shapes.
- Rerunning `python -m core.db` rebuilds every table it defines. This is safe now because all of them come from the project's files. Later parts must make sure a rebuild also restores their tables.
- The load reads `combined_monthly.csv` and does not rerun the cleaning step. Part 7's pipeline joins the two.
- The PostGIS image adds its own `tiger` and `topology` tables. The project does not use them.
- The 300 KB target was measured on the shapes alone. Part 8 must confirm the real response size.

## Demo script (5 minutes max)
1. Run `docker compose ps` and show `groundwater-db` as healthy.
2. Run `.\.venv\Scripts\python.exe -m core.db` and show 35 districts, 9,800 rows in each monthly table, and the run time.
3. Run `docker compose exec db psql -U groundwater -d groundwater -c "SELECT d.name, g.month, g.gws_mm FROM groundwater_monthly g JOIN districts d USING (district_id) WHERE d.name = 'Quetta' ORDER BY g.month DESC LIMIT 5;"` and explain that the values are stored water in mm, averaged over the whole district.
4. Run `.\.venv\Scripts\python.exe -m pytest -q` and show 52 passed.
5. Explain the empty `gaul_code` column and the map simplification table.

## Connections
- **Uses from earlier parts:** `combined_monthly.csv`, boundary checks, flags and constants from Part 1; the Python environment from Part 0.
- **Provides to later parts:** the running database, `core/db.py` and the three tables. Part 3 adds `demand`; Parts 4 to 6 add results; Part 8 serves `geom_simplified` to the website.

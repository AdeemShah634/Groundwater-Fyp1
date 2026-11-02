# Part 02 — explained simply

## The idea in one paragraph
Think of Part 1's cleaned data as a very long printed list. To find one number, you have to read down the list. Part 2 moves that list into a library with a catalogue, so a person can ask for "Quetta, May 2026" and get it straight away. The library is the database. The catalogue is the index. The database sits in its own locked room, which is Docker. It also holds a map of every district, in a full version and a lighter copy for the website.

## New words

| Word | Plain meaning |
|---|---|
| Database | A program that stores tables and answers questions about them quickly |
| PostgreSQL | The database program we use |
| PostGIS | An add-on that teaches PostgreSQL to understand map shapes |
| Docker | Runs a program inside a sealed box, so nothing messy gets installed on Windows |
| Image | The ready-made recipe Docker uses to make the box |
| Container | The running box made from an image |
| Volume | A storage space kept outside the box, so data survives when the box is removed |
| `.env` | A private settings file holding the password; Git ignores it |
| Table | Rows and columns, like one sheet in Excel |
| Query | A question you ask the database |
| SQL | The language used to write those questions |
| Primary key | The column or columns that identify a row, so it cannot be duplicated |
| Foreign key | A rule that a row must point to something that exists, such as a real district |
| Index | A catalogue that lets the database find rows without reading them all |
| Transaction | All-or-nothing work: if one step fails, everything is undone |
| Polygon / MultiPolygon | One closed shape / a group of shapes treated as one, such as a district with an island |
| SRID 4326 | The code meaning coordinates are longitude and latitude |
| Simplify | Removing some points from a border so the shape is lighter, but looks almost the same |
| NULL | The database's word for "empty" |

## Walk through the code

### `docker-compose.yml`
Purpose: the recipe for the database box.
- `image: postgis/postgis:17-3.5` fixes the exact version.
- `${POSTGRES_PASSWORD}` means "take the password from `.env`", so it is not written in this file.
- `127.0.0.1:5432:5432` means only your laptop can connect.
- `db_data:/var/lib/postgresql/data` keeps the data safe outside the box.

### `.env` and `.env.example`
Purpose: `.env` holds the real password and never reaches GitHub. `.env.example` is the blank template that does go to GitHub, so someone else can see which settings are needed.

### `core/db.py`
Purpose: the only file allowed to contain database code.
- `districts = Table(...)` describes a table and its columns. The two monthly tables work the same way.
- `read_database_url` finds the database address and password.
- `compute_area_and_simplified_shapes` asks PostGIS to measure each district and make its lighter copy.
- `load_problems` compares what was stored with what should have been stored.
- `load_database` does everything in one transaction. `with engine.begin()` is the line that makes it all-or-nothing.

### `core/clean.py` (new functions)
Purpose: prepares rows before they go in. It contains no database code.
- `to_multipolygon` turns the 32 single shapes into the MultiPolygon type, so all 35 districts have the same type.
- `split_combined` divides the one combined table into a groundwater table and a rainfall table, and turns `2026-05` into the date `2026-05-01`.

### `tests/test_db.py`
Purpose: proves the database holds the right data.
- It uses a second database, `groundwater_test`, so tests can never damage your real data.
- `test_stored_values_exactly_match_the_csv_text` compares every number with the CSV.
- `test_failed_load_keeps_the_old_data` gives the loader a table with one row missing, and checks the old data is still there.

## What happens when you run it
When you run `python -m core.db`:
1. The boundary file is checked and the shapes are converted.
2. The combined CSV is split into two tables.
3. A transaction opens, and the three tables are created fresh.
4. 35 districts are inserted, and PostGIS adds their areas and lighter shapes.
5. 9,800 groundwater rows and 9,800 rainfall rows are inserted.
6. Everything is checked. If all is right, the work is saved. If not, it is all undone and the error is shown.

## Try it yourself
These are safe, because reading cannot change anything. Run them from `C:\MyProject_Water` in PowerShell.

1. **Ask the database a question:**
   ```powershell
   docker compose exec db psql -U groundwater -d groundwater -c "SELECT name, area_km2 FROM districts ORDER BY area_km2 DESC LIMIT 5;"
   ```
   This shows the five largest districts. Nothing changes, so there is nothing to undo.
2. **Prove the data survives:** run `docker compose down`, then `docker compose up -d --wait`, then repeat experiment 1. The answer is the same because the data is in the volume. Never add `-v` to `down`, because that deletes the volume. If it ever happens, `.\.venv\Scripts\python.exe -m core.db` rebuilds everything.
3. **See a rule protect the data:**
   ```powershell
   docker compose exec db psql -U groundwater -d groundwater -c "INSERT INTO rainfall_monthly VALUES (99, '2003-02-01', 1.0, 'ok');"
   ```
   The database refuses, because district 99 does not exist. Nothing is added, so there is nothing to undo.

## Questions my supervisor might ask

**Why a database instead of CSV files?**
It finds one district's data quickly, handles map shapes, and enforces rules, such as no duplicate months. The website will need all of this.

**Why Docker?**
The database runs the same way on any computer and installs nothing messy on Windows. It also makes deployment easier at the end.

**Where is the password?**
Only in `.env`, which Git ignores. GitHub only has a blank template.

**What if the data load fails halfway?**
Nothing is half-saved. It is one transaction, so the old data stays exactly as it was. A test proves this.

**How do you know the data was stored correctly?**
Every load compares the stored rows with the input before saving. A separate test also compares every value with the CSV using different code.

**What if the database is lost?**
One command rebuilds it from the project's files, because the database is never edited by hand.

**Why is `gaul_code` empty?**
The v2 files contain no codes. Nothing calculated depends on them, and I did not type them in by hand because they would have no recorded source. The column fills in automatically if we use v3 files.

**Why simplify the map?**
The full boundaries are 608 KB, which is slow to send to a website. The lighter copy is 158 KB, and no district's area changes by more than 0.19%. I tested six settings and chose this one from the measurements. Area calculations still use the full shapes.

**What are the weaknesses?**
Neighbouring borders on the lighter map overlap slightly, about 10 km² in total. District areas also differ by up to 0.20% between PostGIS and the demand script, which Part 3 must address.

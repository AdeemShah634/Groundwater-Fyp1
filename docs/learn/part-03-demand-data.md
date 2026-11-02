# Part 03 — explained simply

## The idea in one paragraph
Satellites can see that groundwater is going down, but they cannot see why. To look for a reason, we also need to know who is using the water. Part 3 is like adding a new page to the district record book: how many people live in each district, and how many tubewells (motor-driven wells that pump water up) it has. Those numbers come from the government's census, but its list of districts does not match our map exactly, so one script lines them up. The result goes into the database as one row for each of the 35 map districts.

## New words

| Word | Plain meaning |
|---|---|
| Demand data | Numbers that hint at how much water is being used; here, people and tubewells |
| Proxy | A stand-in. We cannot measure water pumped, so tubewell counts stand in for it |
| PBS | Pakistan Bureau of Statistics, the government office that publishes the census |
| Snapshot | A figure from one moment in time, not a figure that changes month by month |
| Density | An amount per area, such as tubewells per 100 km². A fair way to compare large and small districts |
| Block | Two map districts that PBS counts as one, so they share PBS's figures |
| Estimate | A calculated guess, used only where PBS gives no number, and always flagged |
| Flag | A marker column that says "take note of this row" |
| Double-counting | Counting the same thing twice by accident |
| Sphere / ellipsoid | Two ways to model the Earth's shape: a perfect ball, or a slightly squashed ball that is more accurate |
| Line endings | The hidden characters at the end of each line of a file. Windows and other systems use different ones |

## Walk through the code

### `scripts/prepare_demand_data.py`
Purpose: the only place where PBS's figures are matched to our map.
- `ALIASES` lists other spellings of a district name, such as "Sorab", and turns them all into one name.
- `COMBINED_BLOCKS` says PBS counts Lehri inside Sibi, so both map districts get the same figures.
- `TUBEWELL_PROXY` says Sohbatpur has no figure, so it is estimated from its parent district, Jaffarabad.
- `own[["key", "pct_individually_owned"]]` is the new line that matters. It takes only the percentage from Table 8.12, so no tubewell is counted twice.
- `assert set(no_ownership) == set(TUBEWELL_PROXY)` stops the script if any district except Sohbatpur has no ownership figure. That would usually mean a misspelt name.

### `core/clean.py` — `build_demand_rows`
Purpose: the inspector at the database's door. It reads the script's CSV and refuses it if something is wrong: names that differ from our 35, empty figures, wrong PBS totals, or the wrong district marked as estimated.

### `core/db.py` — the `demand` table
Purpose: describes the new table.
- `primary_key=True` on `district_id` means a district cannot have two rows.
- `ForeignKey("districts.district_id")` means a row must belong to a district that exists.
- `Column("pct_individually_owned", Double)` has no `nullable=False`, so it can be empty. Sohbatpur needs that, because empty is honest and zero would be false.
- `insert_rows(connection, demand, demand_rows)` inside `load_database` means rebuilding the database now also restores this table.

### `tests/test_demand.py`
Purpose: proves the script's numbers are right, using expected numbers worked out separately.
- `test_ownership_table_adds_no_tubewells` checks the total is 147,476 plus Sohbatpur's 45, so nothing was counted twice.
- `test_lehri_and_sibi_share_one_block` recalculates their densities by hand.
- `test_sohbatpur_ownership_stays_empty_never_zero` protects the "never zero" rule.

## What happens when you run it
When you run `python -m scripts.prepare_demand_data`:
1. It reads the map, the population file, the tubewell file and the ownership file.
2. It matches names. If one cannot be matched, it stops and tells you.
3. It estimates Sohbatpur's tubewells and flags them.
4. It calculates densities using the map's areas.
5. It writes `demand_by_district.csv`, then checks the result, and writes `demand_data_notes.md`.

When you then run `python -m core.db`:
1. The inspector checks the CSV.
2. The tables are rebuilt in one all-or-nothing transaction.
3. Stored values are compared with the CSV before anything is saved.

## Try it yourself
These are safe. Run them from `C:\MyProject_Water` in PowerShell.

1. **See the five highest tubewell densities:**
   ```powershell
   docker compose exec db psql -U groundwater -d groundwater -c "SELECT d.name, m.tubewells_total, m.tubewells_per_100_km2 FROM demand m JOIN districts d USING (district_id) ORDER BY m.tubewells_per_100_km2 DESC LIMIT 5;"
   ```
   This only reads, so there is nothing to undo.
2. **Prove the script always gives the same answer:** run `.\.venv\Scripts\python.exe -m scripts.prepare_demand_data`, then `git status`. Git shows no changed files, because the output was identical.
3. **See a rule protect the data:**
   ```powershell
   docker compose exec db psql -U groundwater -d groundwater -c "INSERT INTO demand (district_id, population_2023, tubewells_total, pop_density_per_km2, tubewells_per_100_km2, tubewells_estimated) VALUES (1, 1, 1, 1, 1, 0);"
   ```
   The database refuses, because Awaran (district 1) already has a row. Nothing is added, so there is nothing to undo.

## Questions my supervisor might ask

**Where do these numbers come from?**
Population is from the PBS Census 2023, Table 1. Tubewells are from the PBS Agricultural Census 2024, Table 8.11. Ownership is from Table 8.12. The original PDFs are kept in the project as evidence.

**PBS has 34 districts and your map has 35. How did you handle that?**
PBS counts Lehri inside Sibi. Both map districts get the same figures, and density is calculated over their combined area. A column records that they share figures.

**Why use tubewells per 100 km² and not just the count?**
A big district can have many tubewells spread out thinly. Density lets us compare districts of different sizes fairly.

**What did you do about Sohbatpur?**
PBS gives no tubewell figure. I estimated 45 from Jaffarabad's density and Sohbatpur's area, because Sohbatpur was carved out of Jaffarabad, and flagged it as an estimate. Its ownership share stays empty because I have no basis for it.

**Why not add Table 8.12's tubewells to Table 8.11's?**
They are the same tubewells, counted by owner instead of by power type. District totals are identical. Adding them would double the count, so I only use the ownership percentage.

**What does 91.9% individually owned tell you?**
Most tubewells are managed by individual owners. This is context suggesting that extraction is individually managed. It does not prove over-extraction.

**Which area did you use for density?**
The demand script's map area, measured on a sphere, which totals 346,510 km². PostGIS measures 346,003.5 km² on an ellipsoid. They differ by at most 0.20% per district, and I tested that all 35 districts keep the same ranking order with either one.

**How do you know the CSV matches PBS?**
I compared it with the PDFs. The tubewell tables matched fully. The population PDF's text is jumbled, so I could only confirm that each figure exists in it, and that male, female and transgender add up to the population. I recorded that limit.

**What are the weaknesses?**
These are one-time snapshots, not yearly data. Tubewell counts do not tell us how much water each one pumps. Eight districts have map and PBS areas that differ by more than 20%, so their densities are approximate, and two of the five highest densities are among them. Part 4 repeats the evidence test without those eight.

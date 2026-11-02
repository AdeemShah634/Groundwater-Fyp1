# Build process log

One entry per part, newest at the bottom.

## Part 00 — Audit, clean-up, Git safety (2 November 2026)

**Why:** Prepares the project for every proposal objective and deliverable by making the work recoverable, organised and backed up before any calculations are built.

**What was done:**
1. Audited the folder: 13 files, no Git history, no subfolders, no secrets and no 26-district code.
2. Started Git and connected it to the private GitHub repository.
3. Downloaded and inspected the existing "Initial commit" (`740c89a`, one 74-byte `README.md`), then built on top of it.
4. Added `.gitignore` to keep `.env` files and `.venv` out of Git.
5. Installed Python 3.11.9 beside the existing Python 3.13 and created `.venv`.
6. Moved 12 files into the section 6 folders. All 12 SHA-256 fingerprints were identical before and after.
7. Added `requirements.txt` with only the packages in use.
8. Added `.gitattributes` after Git warned it could change line endings in raw data files.
9. Ran the dead-code check and removed three approved items from `scripts/prepare_demand_data.py`.
10. Wrote the Part 0 documents, committed and pushed.

**Commands to reproduce:**
```powershell
git init
git remote add origin https://github.com/AdeemShah634/Groundwater-Sustainability-Monitoring-Forecasting-System-for-Balochistan.git
git fetch origin
git checkout -b main --track origin/main
winget install --id Python.Python.3.11 --exact --source winget --scope user
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m vulture scripts --min-confidence 80
.\.venv\Scripts\python.exe -m pytest -q
```

**Results:**

| Check | Result |
|---|---|
| Files moved with identical fingerprints | 12 of 12 |
| Satellite CSV rows | 9,800 each, using the v2 column names |
| PBS CSV rows | 34 each |
| `vulture` | No findings |
| `pytest` | No tests ran, because no tests exist yet |
| `prepare_demand_data.py` from its new location | Runs and writes 35 districts |
| Output before and after dead-code removal | Byte-for-byte identical |
| Push check | Laptop and GitHub on the same commit (`92a9a69`) |
| Fresh download from GitHub | 21 files; all 9 raw files byte-identical; no `.env` or `.venv` |

**Decisions:**

| Decision | Reason | Alternative considered |
|---|---|---|
| Push `data/raw/` to the private repository | About 3 MB in total, largest file 1.35 MB; the database must be rebuildable from it | Keep raw data off GitHub, which would leave a fresh copy unable to run |
| Skip the `streamlit-prototype` branch | No prototype exists in the folder or the Initial commit, and Syed Adeem Shah confirmed there is no copy to keep | Wait for a copy to be supplied |
| Python 3.11 in `.venv` | CLAUDE.md requires 3.11; this keeps 3.13 untouched | Use 3.13 for Part 0 only |
| Build on the existing commit | Keeps GitHub's history, so no force-push is needed | Overwrite GitHub's history |
| Commit email `adeemshah634@gmail.com` | Matches the existing GitHub commit | `adeemshah233@gmail.com` |
| Store the proposal in `docs/` | Section 6 has no set place for it | Leave it in the root folder |
| Add `.gitattributes` for `data/raw/` | CLAUDE.md forbids modifying raw data, and Git could otherwise change line endings when restoring files | Change Git's line-ending setting, which depends on each computer |

**Removed / changed:** All in `scripts/prepare_demand_data.py`, after a checkpoint commit and approval:

| Item | Why it was dead | Evidence |
|---|---|---|
| Repeated `block_area` assignment | Overwritten before anything read it | Read by hand; output unchanged |
| Unreachable `else` in the second `block_area` assignment | `pbs_block` is always present | Column created in the script and never dropped; output unchanged |
| Aliases for `sohbatpur`, `washuk`, `lehri` | Each mapped a name to itself | The lookup returns the same name without them; output unchanged |

No obsolete files were found to delete.

**Problems met and how they were solved:**
- `git fetch` failed with "terminal prompts disabled" because the hidden command window could not show a sign-in. Running it in a visible terminal tab allowed the browser sign-in.
- Git warned that line endings could change in raw data. `.gitattributes` now excludes `data/raw/` from conversion.
- The proposal mentions Mapbox, Flask and NASA POWER, which CLAUDE.md excludes. The approved proposal was left unchanged, and CLAUDE.md records the current decisions.

**Next:** Part 1 — Data foundation (35 districts).

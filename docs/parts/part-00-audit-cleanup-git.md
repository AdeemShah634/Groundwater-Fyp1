# Part 00 — Audit, clean-up, Git safety
Completed: 2 November 2026 · Supervisor meeting: not yet recorded

## Goal
Make the project recoverable and organised before calculations are built: place it under version control, connect it to a private GitHub repository, arrange the files in the agreed structure, and remove dead code.

## What was built

| File | Purpose |
|---|---|
| `.gitignore` | Keeps secrets (`.env`), the virtual environment and temporary files out of Git |
| `.gitattributes` | Stops Git converting line endings in `data/raw/` |
| `requirements.txt` | Exact versions of the packages in use: pandas, pytest, vulture |
| `PROGRESS.md` | Roadmap status and open items |
| `docs/PROCESS.md` | Running log of the build |
| `docs/parts/part-00-audit-cleanup-git.md` | This technical record |
| `docs/learn/part-00-audit-cleanup-git.md` | Beginner explanation |

### Inventory after the move

| Location | Contents |
|---|---|
| Root | `CLAUDE.md`, `PROGRESS.md`, `README.md`, `requirements.txt`, `.gitignore`, `.gitattributes` |
| `data/raw/` | 3 satellite files (v2) and 3 PBS CSV files |
| `data/raw/pbs_sources/` | 3 PBS PDF files |
| `earthengine/` | `extract_balochistan_gee.js` |
| `scripts/` | `prepare_demand_data.py` |
| `docs/` | Approved proposal and project documents |

## How to run it
Run from the project root:
```powershell
git status
git log --oneline
.\.venv\Scripts\python.exe -m vulture scripts --min-confidence 80
.\.venv\Scripts\python.exe -m pytest -q
```

## Results

| Dead-code check | Result |
|---|---|
| 1. `vulture` | Clean on `scripts/`; `core/`, `api/` and `tests/` do not exist yet |
| 2. Imports and leftovers | No unused imports, commented-out code or `TODO`s. `print()` remains in `prepare_demand_data.py` as the script's result messages, not debugging |
| 3. Unused files | None. Every file is code, a document or raw data |
| 4. Unused dependencies | None. pandas is imported; pytest and vulture are run as tools |
| 5. Duplicated logic | One repeated line found and removed |
| 6. Obsolete references | None in code or data. The excluded names appear only in CLAUDE.md's rules and this part's record of decisions |

Twelve files were moved with identical SHA-256 fingerprints. The output of `prepare_demand_data.py` was byte-for-byte identical before and after dead-code removal.

## Decisions and why
"Syed" means Syed Adeem Shah chose it directly. "Claude, in approved plan" means Claude proposed it and Syed approved the plan containing it. "Claude, during build" means it was not in the plan, and Syed was told when it was done.

| Decision | Decided by | Reason | Alternative considered |
|---|---|---|---|
| Approve the Part 0 plan | Syed | Required before building | Change the plan |
| Push `data/raw/` to the private repository | Syed | About 3 MB in total, largest file 1.35 MB; the database must be rebuildable from it | Keep raw data off GitHub |
| Skip the `streamlit-prototype` branch | Syed | No copy of the prototype exists to keep | Supply a copy first |
| Install Python 3.11 in `.venv` | Syed | CLAUDE.md requires 3.11; this keeps 3.13 untouched | Use 3.13 for Part 0 only |
| Remove the three dead-code items from `scripts/prepare_demand_data.py` | Syed | They had no effect; the output stayed byte-for-byte identical | Leave the script unchanged |
| Use commit email `adeemshah634@gmail.com` | Syed | Matches the existing GitHub commit | `adeemshah233@gmail.com` |
| Build on the existing Initial commit | Claude, in approved plan | Keeps GitHub's history, so no force-push is needed | Overwrite GitHub's history |
| Store the proposal in `docs/` | Claude, in approved plan | Section 6 has no set place for it | Leave it in the root folder |
| Add `.gitattributes` for `data/raw/` | Claude, during build | CLAUDE.md forbids modifying raw data, and Git could otherwise change line endings when restoring files | Change Git's line-ending setting on each computer |

### Dead code removed

| Item | Why it was dead |
|---|---|
| Repeated `block_area` assignment | Overwritten before anything read it |
| Unreachable `else` in the second `block_area` assignment | `pbs_block` is always present |
| Aliases for `sohbatpur`, `washuk`, `lehri` | Each mapped a name to itself |

## Tests
No automated tests exist yet, so `pytest` reports "no tests ran". This part has no calculation code of its own. The moved files were verified by fingerprint and the script by comparing its output.

## Limitations
- `02_extract_earthengine_30plus.js`, which created the v2 data, is not in the project.
- The Excel originals of Tables 8.11 and 8.12 are not in the project; PDF copies are.
- There is no Streamlit prototype, so no fallback branch exists if React development fails.
- The proposal names Mapbox, Flask and NASA POWER, while CLAUDE.md records Leaflet, FastAPI and CHIRPS as the decisions in use.

## Demo script (5 minutes max)
1. Open the private GitHub repository and show the file structure and commit history.
2. Run `git log --oneline` to show the history starts from the original commit.
3. Open `.gitignore` and explain that secrets cannot be committed.
4. Open `docs/PROCESS.md` and show the record of decisions and removals.
5. Open `PROGRESS.md` and show the roadmap and open items.

## Connections
- **Uses from earlier parts:** none.
- **Provides to later parts:** Git history and backup, the folder structure, Python 3.11 environment, the raw data in `data/raw/`, and the process documents.

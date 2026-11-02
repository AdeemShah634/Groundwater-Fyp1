# Part 00 — explained simply

## The idea in one paragraph
Imagine moving into a new office before starting a big job. First you list everything you own, sort your papers into labelled cabinets, and put a copy in a safe at the bank. That is Part 0. We listed the files, sorted them into folders, and began saving a history of the project on GitHub. We built no groundwater calculations yet.

## New words

| Word | Plain meaning |
|---|---|
| Git | A tool that saves a history of your project, so you can go back to any saved point |
| Repository (repo) | A project folder whose history is tracked by Git |
| Commit | One saved point in that history, with a short message |
| Branch | A separate line of history; ours is called `main` |
| GitHub | A website that stores a copy of your repository online |
| Remote / `origin` | The online copy, and the short name Git uses for its address |
| Fetch | Download new history from GitHub without changing your files |
| Push | Upload your new commits to GitHub |
| Force-push | Overwrite the history on GitHub. We did not do this |
| `.gitignore` | A list of files Git must never save |
| `.gitattributes` | Special handling rules for files; ours protects raw data |
| `.env` | A private file for passwords and keys, which never goes to GitHub |
| Fingerprint (SHA-256) | A long code calculated from a file. If one byte changes, the code changes |
| Virtual environment (`.venv`) | A private package folder for this project only |
| Package | Ready-made code you install, such as pandas |
| Dead code | Code that does nothing or is never used |
| vulture | A tool that searches for unused code |
| pytest | A tool that runs automated tests |
| Line endings | Invisible characters marking the end of each line; Windows and other systems can differ |

## Walk through the code

### `.gitignore`
Purpose: keeps private and temporary files out of Git.
- `.env` blocks the private secrets file.
- `.env.*` blocks other versions of it, such as `.env.local`.
- `!.env.example` makes one exception, because that future template holds no real secrets.
- `.venv/` skips the package folder, since `requirements.txt` can rebuild it.

### `.gitattributes`
Purpose: protects the raw data.
- `data/raw/** -text` tells Git to keep every raw file's bytes exactly as they are.

### `requirements.txt`
Purpose: a shopping list of packages with exact versions.
- `pandas==3.1.0` is needed by `prepare_demand_data.py` to work with tables.
- `pytest==9.2.0` runs tests.
- `vulture==2.16` looks for unused code.

### `scripts/prepare_demand_data.py` (three small removals)
Purpose: builds one table of population and tubewells per district. Part 3 will use it properly.
- We removed a line that calculated `block_area` and was overwritten before anyone read it.
- We removed an `else` that could never run.
- We removed three aliases that translated a name into the same name.
- The results did not change at all, and we proved it by comparing fingerprints.

## What happens when you run it
Part 0 is setup, so there is no program to run yet. These are the steps we followed:
1. Git started tracking the folder.
2. You signed in to GitHub in your own browser, so your password was never shared.
3. Git downloaded your Initial commit, which held only a `README.md`.
4. Python 3.11 was installed and `.venv` was created.
5. Each file's fingerprint was saved, the files were moved, and the fingerprints were compared.
6. Everything was saved as a commit, so the dead-code removal could be undone.
7. Dead code was removed, and the script's output was compared before and after.
8. The documents were written and everything was pushed to GitHub.

## Try it yourself
These are safe. Ask Claude to run them if you prefer.
1. **See the history:** run `git log --oneline`. This only reads, so there is nothing to undo.
2. **Check your folder is saved:** run `git status`. "Nothing to commit" means everything is saved.
3. **See a fingerprint:** run `Get-FileHash data\raw\balochistan_rainfall_monthly.csv`. This only reads the file, so do not edit raw data to test it.

## Questions my supervisor might ask

**Why use Git and GitHub?**
So every change is recorded and can be undone, and a copy exists if my laptop fails.

**How do you know the data was not changed when you moved it?**
We compared SHA-256 fingerprints before and after the move. All 12 files matched exactly.

**Why is raw data on GitHub if large files should be avoided?**
The files are small, about 3 MB in total. The database must be rebuildable from them, and the repository is private.

**How do you keep passwords out of GitHub?**
Secrets only go in `.env`, and `.gitignore` tells Git never to save that file.

**Why Python 3.11 when the laptop has 3.13?**
The project specifies 3.11. A virtual environment lets the project use it without affecting anything else.

**What dead code did you find?**
Three small things in one script. We saved a checkpoint first, removed them, and showed that the output stayed byte-for-byte the same.

**Why are there no tests yet?**
Part 0 has no calculation code to test. Tests start with the first code in `core/`. We verified this part using fingerprints and output comparison.

**Where is the Streamlit prototype?**
There was no copy to keep, so we wrote that down. It means there is no Streamlit fallback if React has problems.

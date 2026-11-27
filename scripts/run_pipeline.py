"""Run every step of the project in order, from the raw files to the database, with one command.

Run from the project root:
    python -m scripts.run_pipeline           # the forecasts are refitted only if something they use has changed
    python -m scripts.run_pipeline --fresh   # every step is redone from data/raw/, the 3-minute refit included

The heavy work happens here, once, so the API and the website only read its results (CLAUDE.md section 7b).
"""

import argparse
import logging
import subprocess
import sys
import time
from datetime import datetime, timezone

from core import analysis, clean, config, db, evaluate, model_choice, risk_index, stress

logger = logging.getLogger(__name__)


# --- The steps. Each may return a short note for the run log. ---

def step_clean():
    """Check the raw files and clean them (Part 1), then stop if any month is not whole (Part 7)."""
    combined = clean.run_cleaning()
    clean.check_usable(combined)
    folder = config.SATELLITE_DIR.relative_to(config.PROJECT_ROOT).as_posix()
    return f"{len(combined):,} rows, {combined['month'].min()} to {combined['month'].max()}, from {folder}/"


def step_demand():
    """Run scripts/prepare_demand_data.py unchanged, in its own process, so its tested logic is never copied."""
    subprocess.run([sys.executable, "-m", "scripts.prepare_demand_data"], check=True, cwd=config.PROJECT_ROOT)


def step_trends():
    """Write the trend report and the evidence-test charts (Part 4)."""
    analysis.run_analysis()


def step_forecasts(fresh):
    """Backtest the models and make the forecasts (Part 5). With fresh, refit even if nothing has changed."""
    if evaluate.run_forecasting(force=fresh):
        return "models fitted"
    return "saved results kept: data, settings and code unchanged"


def step_reliable_horizon():
    """Work out the reliable horizon H from the saved backtest (step S3) and write its report."""
    return f"H = {model_choice.write_horizon_report()} months"


def step_stress():
    """Write the stress-level report and maps (Part 6)."""
    stress.run_stress()


def step_risk():
    """Write the risk-index report and charts (Part 6)."""
    risk_index.run_risk_index()


def step_database(started_at, notes, database_url):
    """Rebuild every table (Part 2) and record this run in the same transaction."""
    summary = db.load_database(database_url, run={"started_at": started_at, "notes": notes})
    return (f"{summary['groundwater_rows']:,} groundwater rows, {summary['forecast_rows']:,} forecast rows, "
            f"{summary['stress_rows']:,} stress rows, {summary['risk_rows']} risk rows")


def pipeline_steps(fresh, started_at, finished, database_url):
    """Take --fresh, the start time, the list that collects finished steps, and the database address; return the
    steps in order, as (description, function) pairs."""
    return [
        ("Check and clean the raw files (Part 1)", step_clean),
        ("Prepare the demand data (Part 3)", step_demand),
        ("Trends and evidence test (Part 4)", step_trends),
        ("Forecasts and backtest (Part 5)", lambda: step_forecasts(fresh)),
        ("Reliable horizon H (step S3)", step_reliable_horizon),
        ("Stress levels (Part 6)", step_stress),
        ("Risk index (Part 6)", step_risk),
        # The run log's note is written when this step starts, so it holds the times of every step before it
        ("Rebuild the database and record the run (Part 2)",
         lambda: step_database(started_at, run_notes(fresh, finished), database_url)),
    ]


# --- Running them ---

def run_steps(steps, finished):
    """Take (description, function) pairs; run them in order, logging each one's time, and add
    (description, seconds, note) to finished as each one ends. An error stops the run at once."""
    for number, (description, function) in enumerate(steps, start=1):
        logger.info("Step %d of %d: %s", number, len(steps), description)
        began = time.perf_counter()
        note = function()
        seconds = time.perf_counter() - began
        finished.append((description, seconds, note))
        logger.info("Step %d done in %.1f s%s", number, seconds, f": {note}" if note else "")


def run_notes(fresh, finished):
    """Take --fresh and the finished steps; return the run log's note: how the run was started and each step's time."""
    times = "; ".join(f"{description} {seconds:.1f} s" + (f" ({note})" if note else "")
                      for description, seconds, note in finished)
    return f"{'--fresh' if fresh else 'normal run'}. {times}"


def record_failure(started_at, notes, database_url):
    """Record a failed run in the run log. If even that fails, only warn: the step's own error matters more."""
    try:
        db.record_run({"started_at": started_at, "finished_at": datetime.now(timezone.utc), "data_last_month": None,
                       "status": config.RUN_FAILED, "notes": notes}, database_url)
    except Exception as error:  # Any reason at all; the step's error is raised next either way
        logger.warning("The failed run could not be recorded in the run log: %s", error)


def run_pipeline(fresh=False, database_url=None, steps=None):
    """Run every step in order; return the finished steps as (description, seconds, note).

    The database is checked first, so a stopped database fails the run in seconds rather than after the forecasts.
    If a step fails, the run is recorded as failed (when the database can be reached) and the error is raised again.
    steps replaces the real steps; the tests use it.
    """
    started_at = datetime.now(timezone.utc)
    db.check_connection(database_url)
    finished = []
    steps = steps or pipeline_steps(fresh, started_at, finished, database_url)
    try:
        run_steps(steps, finished)
    except Exception as error:
        failed_step = len(finished) + 1
        record_failure(started_at, f"{run_notes(fresh, finished)}. Stopped at step {failed_step} of {len(steps)} "
                                   f"({steps[failed_step - 1][0]}): {type(error).__name__}: {error}", database_url)
        raise
    return finished


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run every step of the project in order, from the raw files to the "
                                                 "database.")
    parser.add_argument("--fresh", action="store_true",
                        help="redo every step from data/raw/, refitting the forecasts even if nothing has changed")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    run_pipeline(fresh=arguments.fresh)
    logger.info("Pipeline finished in %.1f seconds", time.perf_counter() - started)

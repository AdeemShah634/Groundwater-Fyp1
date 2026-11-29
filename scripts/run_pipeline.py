import argparse
import logging
import subprocess
import sys
import time
from datetime import datetime, timezone

from core import analysis, clean, config, db, evaluate, model_choice, risk_index, stress

logger = logging.getLogger(__name__)


def step_clean():
    combined = clean.run_cleaning()
    clean.check_usable(combined)
    folder = config.SATELLITE_DIR.relative_to(config.PROJECT_ROOT).as_posix()
    return f"{len(combined):,} rows, {combined['month'].min()} to {combined['month'].max()}, from {folder}/"


def step_demand():
    subprocess.run([sys.executable, "-m", "scripts.prepare_demand_data"], check=True, cwd=config.PROJECT_ROOT)


def step_trends():
    analysis.run_analysis()


def step_forecasts(fresh):
    if evaluate.run_forecasting(force=fresh):
        return "models fitted"
    return "saved results kept: data, settings and code unchanged"


def step_reliable_horizon():
    return f"H = {model_choice.write_horizon_report()} months"


def step_stress():
    stress.run_stress()


def step_risk():
    risk_index.run_risk_index()


def step_database(started_at, notes, database_url):
    summary = db.load_database(database_url, run={"started_at": started_at, "notes": notes})
    return (f"{summary['groundwater_rows']:,} groundwater rows, {summary['forecast_rows']:,} forecast rows, "
            f"{summary['stress_rows']:,} stress rows, {summary['risk_rows']} risk rows")


def pipeline_steps(fresh, started_at, finished, database_url):
    return [
        ("Check and clean the raw files (Part 1)", step_clean),
        ("Prepare the demand data (Part 3)", step_demand),
        ("Trends and evidence test (Part 4)", step_trends),
        ("Forecasts and backtest (Part 5)", lambda: step_forecasts(fresh)),
        ("Reliable horizon H (step S3)", step_reliable_horizon),
        ("Stress levels (Part 6)", step_stress),
        ("Risk index (Part 6)", step_risk),
        ("Rebuild the database and record the run (Part 2)",
         lambda: step_database(started_at, run_notes(fresh, finished), database_url)),
    ]


def run_steps(steps, finished):
    for number, (description, function) in enumerate(steps, start=1):
        logger.info("Step %d of %d: %s", number, len(steps), description)
        began = time.perf_counter()
        note = function()
        seconds = time.perf_counter() - began
        finished.append((description, seconds, note))
        logger.info("Step %d done in %.1f s%s", number, seconds, f": {note}" if note else "")


def run_notes(fresh, finished):
    times = "; ".join(f"{description} {seconds:.1f} s" + (f" ({note})" if note else "")
                      for description, seconds, note in finished)
    return f"{'--fresh' if fresh else 'normal run'}. {times}"


def record_failure(started_at, notes, database_url):
    try:
        db.record_run({"started_at": started_at, "finished_at": datetime.now(timezone.utc), "data_last_month": None,
                       "status": config.RUN_FAILED, "notes": notes}, database_url)
    except Exception as error:
        logger.warning("The failed run could not be recorded in the run log: %s", error)


def run_pipeline(fresh=False, database_url=None, steps=None):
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

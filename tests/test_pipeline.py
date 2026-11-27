"""Tests for scripts/run_pipeline.py: the order of the steps, their times, and what is recorded when one fails.

Small stand-in steps replace the real ones, which have their own tests and take minutes together.
"""

import logging
import re

import pytest

from core import clean, config, db, evaluate
from scripts import run_pipeline


@pytest.fixture
def recorded(monkeypatch):
    """Leave the database out: the connection check passes, and runs recorded as failed are collected here."""
    runs = []
    monkeypatch.setattr(db, "check_connection", lambda database_url=None: None)
    monkeypatch.setattr(db, "record_run", lambda run, database_url=None: runs.append(run))
    return runs


def test_steps_run_in_order_and_are_timed(recorded):
    order = []
    steps = [("first", lambda: order.append(1)), ("second", lambda: order.append(2) or "a note")]
    finished = run_pipeline.run_pipeline(steps=steps)
    assert order == [1, 2]
    assert [(description, note) for description, _, note in finished] == [("first", None), ("second", "a note")]
    assert all(seconds >= 0 for _, seconds, _ in finished)
    assert recorded == []  # A successful run is recorded by the database step itself


def test_a_failed_step_stops_the_run_and_is_recorded(recorded):
    def broken():
        raise clean.DataValidationError("a month is not whole")

    later = []
    steps = [("first", lambda: None), ("second", broken), ("third", lambda: later.append(3))]
    with pytest.raises(clean.DataValidationError, match="not whole"):
        run_pipeline.run_pipeline(steps=steps)
    assert later == []
    (run,) = recorded
    assert (run["status"], run["data_last_month"]) == (config.RUN_FAILED, None)
    assert run["notes"].startswith("normal run. first ")
    assert run["notes"].endswith("Stopped at step 2 of 3 (second): DataValidationError: a month is not whole")
    assert run["finished_at"] >= run["started_at"]


def test_a_stopped_database_stops_the_run_before_any_step(monkeypatch):
    def unreachable(database_url=None):
        raise db.DatabaseUnavailableError("Open Docker Desktop")

    monkeypatch.setattr(db, "check_connection", unreachable)
    ran = []
    with pytest.raises(db.DatabaseUnavailableError):
        run_pipeline.run_pipeline(steps=[("first", lambda: ran.append(1))])
    assert ran == []


def test_a_failure_to_record_does_not_hide_the_step_error(monkeypatch, caplog):
    def cannot_record(run, database_url=None):
        raise db.DatabaseUnavailableError("gone")

    def broken():
        raise ValueError("the step's own error")

    monkeypatch.setattr(db, "check_connection", lambda database_url=None: None)
    monkeypatch.setattr(db, "record_run", cannot_record)
    with caplog.at_level(logging.WARNING), pytest.raises(ValueError, match="the step's own error"):
        run_pipeline.run_pipeline(steps=[("only", broken)])
    assert "could not be recorded" in caplog.text


@pytest.mark.parametrize("fresh", [True, False])
def test_fresh_refits_the_forecasts(monkeypatch, fresh):
    asked = []
    monkeypatch.setattr(evaluate, "run_forecasting", lambda force=False: asked.append(force) or force)
    note = run_pipeline.step_forecasts(fresh)
    assert asked == [fresh]
    assert note == ("models fitted" if fresh else "saved results kept: data, settings and code unchanged")


def test_database_step_records_the_run_with_the_notes(monkeypatch):
    seen = {}

    def fake_load(database_url=None, run=None):
        seen.update(run)
        return {"groundwater_rows": 9800, "forecast_rows": 6300, "stress_rows": 11900, "risk_rows": 35}

    monkeypatch.setattr(db, "load_database", fake_load)
    note = run_pipeline.step_database("start time", "the notes", None)
    assert seen == {"started_at": "start time", "notes": "the notes"}
    assert note == "9,800 groundwater rows, 6,300 forecast rows, 11,900 stress rows, 35 risk rows"


def test_the_real_steps_cover_every_part_in_order():
    steps = run_pipeline.pipeline_steps(fresh=False, started_at=None, finished=[], database_url=None)
    parts = [re.search(r"\((Part \d+|step S\d+)\)$", description).group(1) for description, _ in steps]
    assert parts == ["Part 1", "Part 3", "Part 4", "Part 5", "step S3", "Part 6", "Part 6", "Part 2"]


def test_run_notes_list_each_step_time():
    notes = run_pipeline.run_notes(True, [("Clean", 1.234, "9,800 rows"), ("Trends", 2.0, None)])
    assert notes == "--fresh. Clean 1.2 s (9,800 rows); Trends 2.0 s"

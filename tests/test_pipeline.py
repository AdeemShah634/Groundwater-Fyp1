# Tests that the pipeline runs its four steps in order and stops at a failure.

import pytest

from core import clean, db
from scripts import run_pipeline


@pytest.fixture
def recorded(monkeypatch):
    runs = []
    monkeypatch.setattr(db, "check_connection", lambda database_url=None: None)
    monkeypatch.setattr(db, "record_run", lambda run, database_url=None: runs.append(run))
    return runs


def test_four_steps_in_order(recorded, monkeypatch):
    order = []
    monkeypatch.setattr(run_pipeline, "step_clean", lambda: order.append("clean"))
    monkeypatch.setattr(run_pipeline, "step_demand", lambda: order.append("demand"))
    monkeypatch.setattr(run_pipeline, "step_forecasts", lambda fresh: order.append(f"forecasts, fresh {fresh}"))
    monkeypatch.setattr(run_pipeline, "step_database", lambda *_: order.append("database"))
    run_pipeline.run_pipeline(fresh=True)
    assert order == ["clean", "demand", "forecasts, fresh True", "database"]
    assert recorded == []


def test_failed_step_stops_the_run(recorded):
    def broken():
        raise clean.DataValidationError("a month is missing")

    later = []
    with pytest.raises(clean.DataValidationError):
        run_pipeline.run_pipeline(steps=[("first", broken), ("second", lambda: later.append("ran"))])
    assert later == []
    assert [run["status"] for run in recorded] == ["failed"]
    assert "a month is missing" in recorded[0]["notes"]


def test_stopped_database_stops_the_run(monkeypatch):
    def unreachable(database_url=None):
        raise db.DatabaseUnavailableError

    monkeypatch.setattr(db, "check_connection", unreachable)
    with pytest.raises(db.DatabaseUnavailableError):
        run_pipeline.run_pipeline(steps=[("first", lambda: pytest.fail("a step ran"))])

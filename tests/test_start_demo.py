"""Tests for scripts/start_demo.py, with stand-ins for Docker, the pipeline and the servers. Nothing is started."""

import contextlib
import re
import subprocess

import pytest

from core import config, db
from scripts import start_demo


def test_the_website_passes_api_requests_to_the_api_port_in_config():
    # vite.config.js (JavaScript) cannot read core/config.py, so this test keeps the two equal
    settings = (config.PROJECT_ROOT / "web" / "vite.config.js").read_text(encoding="utf-8")
    assert f'"/api": "http://127.0.0.1:{config.API_PORT}"' in settings
    assert re.search(rf"preview: \{{ port: {config.WEB_PORT},", settings)


def test_a_missing_program_is_reported_with_what_to_do(monkeypatch):
    monkeypatch.setattr(start_demo.shutil, "which", lambda name: None)
    with pytest.raises(start_demo.DemoError, match="nodejs.org"):
        start_demo.program("node", "Install Node.js (LTS) from https://nodejs.org, then run this again.")


def test_docker_that_cannot_start_the_database_is_reported_with_what_to_do(monkeypatch):
    monkeypatch.setattr(start_demo.shutil, "which", lambda name: name)
    monkeypatch.setattr(start_demo.subprocess, "run", lambda *args, **_options: subprocess.CompletedProcess(args, 1))
    with pytest.raises(start_demo.DemoError, match="docker compose up -d --wait"):
        start_demo.start_database()


@pytest.mark.parametrize("latest, runs_pipeline", [
    ({"data_last_month": config.LAST_MONTH}, False),  # The database holds the files in use: start at once
    ({"data_last_month": "2001-01"}, True),  # Older data: rebuild first
    (None, True),  # No run recorded: build first
])
def test_the_pipeline_runs_only_when_the_database_lacks_the_files_in_use(monkeypatch, latest, runs_pipeline):
    class StandInEngine:
        def connect(self):
            return contextlib.nullcontext("connection")

        def dispose(self):
            pass

    calls = []
    monkeypatch.setattr(db, "get_engine", lambda *_args, **_options: StandInEngine())
    monkeypatch.setattr(db, "read_latest_run", lambda connection: latest)
    monkeypatch.setattr(start_demo.subprocess, "run", lambda command, **_options: calls.append(command))
    start_demo.ensure_results()
    assert bool(calls) == runs_pipeline
    if runs_pipeline:
        assert calls[0][1:] == ["-m", "scripts.run_pipeline"]


def test_a_server_that_never_answers_stops_the_start_with_a_clear_message(monkeypatch):
    monkeypatch.setattr(start_demo, "answers", lambda url: False)
    with pytest.raises(start_demo.DemoError, match="did not answer within 1 seconds"):
        start_demo.wait_until_answers("http://127.0.0.1:1/", seconds=1)


def test_a_server_that_stops_while_starting_is_reported(monkeypatch):
    class Stopped:
        returncode = 3

        def poll(self):
            return self.returncode

    monkeypatch.setattr(start_demo, "answers", lambda url: False)
    with pytest.raises(start_demo.DemoError, match="exit code 3"):
        start_demo.wait_until_answers("http://127.0.0.1:1/", Stopped())


def test_servers_that_already_answer_are_reused_and_never_stopped(monkeypatch):
    monkeypatch.setattr(start_demo, "answers", lambda url: True)
    monkeypatch.setattr(start_demo.subprocess, "Popen", lambda *_args, **_options: pytest.fail("started a server"))
    assert start_demo.start_servers("node") == []

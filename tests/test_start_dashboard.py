# Tests the start and stop files and the script behind them.

import contextlib
import subprocess

import pytest

from core import config, db
from scripts import start_dashboard

NETSTAT = """
  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1100
  TCP    127.0.0.1:8001         0.0.0.0:0              LISTENING       2200
  TCP    127.0.0.1:8001         127.0.0.1:51000        ESTABLISHED     3300
  TCP    [::1]:4174             [::]:0                 LISTENING       4400
"""


def read(name):
    return (config.PROJECT_ROOT / name).read_text(encoding="utf-8")


def test_start_and_stop_files():
    for name, command in (("start_fyp1.bat", "%*"), ("stop_fyp1.bat", "--stop")):
        text = read(name)
        assert 'cd /d "%~dp0"' in text
        assert 'if not exist ".venv\\Scripts\\python.exe"' in text
        assert f'".venv\\Scripts\\python.exe" -m scripts.start_dashboard {command}' in text
    assert 'if not exist ".env"' in read("start_fyp1.bat")
    assert read(".env.example").count("CHANGE_ME") == 2


def test_ports_match_in_every_file():
    website, database = read("web/vite.config.js"), read("docker-compose.yml")
    assert (config.API_PORT, config.WEB_PORT) == (8001, 4174)
    assert '"/api": "http://127.0.0.1:8001"' in website and "preview: { port: 4174," in website
    assert '"127.0.0.1:5433:5432"' in database and "container_name: gw-fyp1-db" in database
    assert "@127.0.0.1:5433/" in read(".env.example")


def test_docker_problems_are_reported(monkeypatch):
    monkeypatch.setattr(start_dashboard.shutil, "which", lambda name: None)
    with pytest.raises(start_dashboard.DashboardError, match="Install Docker Desktop"):
        start_dashboard.start_database()
    monkeypatch.setattr(start_dashboard.shutil, "which", lambda name: name)
    monkeypatch.setattr(start_dashboard.subprocess, "run", lambda command, **_: subprocess.CompletedProcess(command, 1))
    with pytest.raises(start_dashboard.DashboardError, match="docker compose up"):
        start_dashboard.start_database()


@pytest.mark.parametrize("latest_run, runs", [({"data_last_month": config.LAST_MONTH}, 0),
                                              ({"data_last_month": "2001-01"}, 1), (None, 1)])
def test_pipeline_runs_only_when_needed(monkeypatch, latest_run, runs):
    class Engine:
        def connect(self):
            return contextlib.nullcontext()

        def dispose(self):
            pass

    commands = []
    monkeypatch.setattr(db, "get_engine", Engine)
    monkeypatch.setattr(db, "read_latest_run", lambda connection: latest_run)
    monkeypatch.setattr(start_dashboard.subprocess, "run", lambda command, **_: commands.append(command[1:]))
    start_dashboard.ensure_results()
    assert commands == [["-m", "scripts.run_pipeline"]] * runs


def test_silent_server_stops_the_start(monkeypatch):
    monkeypatch.setattr(start_dashboard, "answers", lambda url: False)
    with pytest.raises(start_dashboard.DashboardError, match="did not answer"):
        start_dashboard.wait_until_answers("http://127.0.0.1:1/", seconds=1)


# Process 1100 uses another port, 3300 is only a visitor, and 4400 is not Python or Node.
def test_stop_ends_only_the_dashboard(monkeypatch):
    ended = []

    def run(command, **_):
        if command[0] == "taskkill":
            ended.append(command[2])
        return subprocess.CompletedProcess(command, 0, stdout=NETSTAT)

    monkeypatch.setattr(start_dashboard.subprocess, "run", run)
    monkeypatch.setattr(start_dashboard, "program_name", {2200: "python.exe", 4400: "other.exe"}.get)
    assert start_dashboard.stop_servers() == [2200]
    assert ended == ["2200"]

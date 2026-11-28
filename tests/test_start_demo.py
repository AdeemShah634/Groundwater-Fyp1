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


START_FILE, STOP_FILE = "start_fyp1.bat", "stop_fyp1.bat"


# --- Stopping (step F4): python -m scripts.start_demo --stop, behind the stop file ---

NETSTAT = """
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1100
  TCP    127.0.0.1:{api}         0.0.0.0:0              LISTENING       2200
  TCP    127.0.0.1:{api}         127.0.0.1:51000        ESTABLISHED     2200
  TCP    127.0.0.1:51000        127.0.0.1:{api}         ESTABLISHED     3300
  TCP    [::1]:{web}             [::]:0                 LISTENING       4400
  UDP    0.0.0.0:{web}           *:*                                    5500
""".format(api=config.API_PORT, web=config.WEB_PORT)


def test_only_the_processes_listening_on_the_two_ports_are_found():
    # A listening line is told by its foreign address, not by the State word, which is in the computer's language
    assert start_demo.listening_processes(NETSTAT, (config.API_PORT, config.WEB_PORT)) == {2200, 4400}


def test_the_program_name_is_read_from_tasklist(monkeypatch):
    answers = iter(['"node.exe","4400","Console","1","61,000 K"', "INFO: No tasks are running which match."])
    monkeypatch.setattr(start_demo.subprocess, "run",
                        lambda command, **_options: subprocess.CompletedProcess(command, 0, stdout=next(answers)))
    assert start_demo.program_name(4400) == "node.exe"
    assert start_demo.program_name(4400) == ""  # The process has ended


def test_stop_ends_only_python_and_node_listening_on_the_two_ports(monkeypatch):
    killed = []

    def stand_in_run(command, **_options):
        if command[0] == "taskkill":
            killed.append(int(command[2]))
        return subprocess.CompletedProcess(command, 0, stdout=NETSTAT if command[0] == "netstat" else "")

    monkeypatch.setattr(start_demo.subprocess, "run", stand_in_run)
    monkeypatch.setattr(start_demo, "program_name", {2200: "python.exe", 4400: "other.exe"}.get)
    assert start_demo.stop_servers() == [2200]
    assert killed == [2200]  # The unknown program on the website's port is left running


def test_stopping_removes_the_container_but_keeps_its_data(monkeypatch):
    calls = []
    monkeypatch.setattr(start_demo.shutil, "which", lambda name: name)
    monkeypatch.setattr(start_demo.subprocess, "run",
                        lambda command, **_options: calls.append(command) or subprocess.CompletedProcess(command, 0))
    start_demo.stop_database()
    assert calls == [["docker", "compose", "down"]]  # Without -v, so the data volume stays


def test_docker_that_cannot_stop_the_database_is_reported_with_what_to_do(monkeypatch):
    monkeypatch.setattr(start_demo.shutil, "which", lambda name: name)
    monkeypatch.setattr(start_demo.subprocess, "run", lambda *args, **_options: subprocess.CompletedProcess(args, 1))
    with pytest.raises(start_demo.DemoError, match="Engine running"):
        start_demo.stop_database()


def test_the_double_click_files_run_the_start_and_stop_commands_from_their_own_folder():
    start = (config.PROJECT_ROOT / START_FILE).read_text(encoding="utf-8")
    stop = (config.PROJECT_ROOT / STOP_FILE).read_text(encoding="utf-8")
    for text in (start, stop):
        assert 'cd /d "%~dp0"' in text  # Wherever it is double-clicked from
        assert 'if not exist ".venv\\Scripts\\python.exe"' in text  # A missing Python setup is explained
    assert '".venv\\Scripts\\python.exe" -m scripts.start_demo %*' in start
    assert '".venv\\Scripts\\python.exe" -m scripts.start_demo --stop' in stop


def test_the_fyp1_database_has_its_own_project_container_port_and_volume():
    # Never the complete project's: groundwater-db on port 5432 with the volume myproject_water_db_data
    compose = (config.PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "name: gw-fyp1" in compose and "container_name: gw-fyp1-db" in compose
    assert '"127.0.0.1:5433:5432"' in compose
    assert "@127.0.0.1:5433/" in (config.PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert (config.API_PORT, config.WEB_PORT) == (8001, 4174)

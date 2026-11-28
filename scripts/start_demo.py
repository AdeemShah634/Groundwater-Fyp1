"""One command to start the dashboard for a demonstration (step A5): the database, the API and the website, then the
browser. Run from the project root:  .\\.venv\\Scripts\\python.exe -m scripts.start_demo   (or double-click
start_fyp1.bat). Ctrl+C stops what this command started; anything that was already running is left running. The
browser tests (tests/conftest.py) use the same functions to build and start the website.

--check starts everything, confirms that it answers, and stops again. --no-browser leaves the browser closed.
--stop (or double-click stop_fyp1.bat, step F4) stops the API and the website wherever they were started, then
removes the database container. Its data volume stays, so the next start is quick.
"""

import argparse
import logging
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser

from sqlalchemy.exc import OperationalError

from core import config, db

logger = logging.getLogger(__name__)

WEB_DIR = config.PROJECT_ROOT / "web"
VITE = WEB_DIR / "node_modules" / "vite" / "bin" / "vite.js"
API_URL = f"http://127.0.0.1:{config.API_PORT}"
WEB_URL = f"http://localhost:{config.WEB_PORT}"
# --stop ends only these programs on the two ports: the API runs in Python, the website in Node
SERVER_PROGRAMS = ("python.exe", "node.exe")


class DemoError(Exception):
    """Something the demonstration needs is missing; the message says what to do."""


def program(name, advice):
    """Take a program's name and what to do if it is missing; return its full path."""
    path = shutil.which(name)
    if path is None:
        raise DemoError(f"{name} was not found. {advice}")
    return path


def start_database():
    """Start the database container and wait until it accepts connections."""
    docker = program("docker", "Install Docker Desktop, open it and wait for 'Engine running'.")
    if subprocess.run([docker, "compose", "up", "-d", "--wait"], cwd=config.PROJECT_ROOT).returncode != 0:
        raise DemoError(f"Docker could not start the database. {config.DATABASE_HELP}")
    db.check_connection()


def results_are_current():
    """Return True if the database holds a successful pipeline run on the satellite files in use."""
    engine = db.get_engine()
    try:
        with engine.connect() as connection:
            latest = db.read_latest_run(connection)
    except OperationalError:  # The project's database has not been created yet
        return False
    finally:
        engine.dispose()
    return latest is not None and latest["data_last_month"] == config.LAST_MONTH


def ensure_results():
    """Run the pipeline if the database does not hold the results of the files in use (the first time on a computer,
    or after a data update); otherwise do nothing."""
    if results_are_current():
        logger.info("The database holds the results for data to %s.", config.LAST_MONTH)
        return
    logger.info("The database does not hold the results for data to %s: running the pipeline (a few minutes)...",
                config.LAST_MONTH)
    subprocess.run([sys.executable, "-m", "scripts.run_pipeline"], cwd=config.PROJECT_ROOT, check=True)


def build_website(node):
    """Take node's path; install the website's libraries if they are missing, then build the website into web/dist/."""
    if not VITE.exists():
        npm = program("npm", "Install Node.js (LTS) from https://nodejs.org, then run this again.")
        logger.info("Installing the website's libraries (once per computer)...")
        subprocess.run([npm, "ci", "--prefix", str(WEB_DIR)], check=True)
    logger.info("Building the website...")
    subprocess.run([node, str(VITE), "build", str(WEB_DIR), "--config", str(WEB_DIR / "vite.config.js"),
                    "--logLevel", "warn"], check=True)


def answers(url, timeout=2):
    """Take an address; return True if a server there answers it successfully."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200
    except OSError:
        return False


def wait_until_answers(url, process=None, seconds=config.DEMO_START_TIMEOUT_SECONDS):
    """Take an address and the process meant to answer it; wait until it answers, or stop with what went wrong."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if answers(url):
            return
        if process is not None and process.poll() is not None:
            raise DemoError(f"The server for {url} stopped while starting (exit code {process.returncode}).")
        time.sleep(0.5)
    raise DemoError(f"{url} did not answer within {seconds} seconds.")


def start_servers(node):
    """Start the API and the website unless they already answer; return the processes this command started."""
    started = []
    if answers(f"{API_URL}/api/meta"):
        logger.info("The API is already running on port %s.", config.API_PORT)
    else:
        logger.info("Starting the API on port %s...", config.API_PORT)
        api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--port", str(config.API_PORT),
                                "--log-level", "warning"], cwd=config.PROJECT_ROOT)
        started.append(api)
        wait_until_answers(f"{API_URL}/api/meta", api)
    if answers(WEB_URL):
        logger.info("The website is already running on port %s.", config.WEB_PORT)
    else:
        logger.info("Starting the website on port %s...", config.WEB_PORT)
        web = subprocess.Popen([node, str(VITE), "preview", str(WEB_DIR), "--config", str(WEB_DIR / "vite.config.js"),
                                "--logLevel", "warn"], cwd=config.PROJECT_ROOT)
        started.append(web)
        wait_until_answers(WEB_URL, web)
    wait_until_answers(f"{WEB_URL}/api/meta")  # The website passes /api/... on to the API
    return started


def stop(processes):
    """Stop the processes this command started."""
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


def listening_processes(netstat_text, ports):
    """Take the text of `netstat -ano` and some ports; return the ids of the processes listening on those ports.

    A listening line's foreign address is 0.0.0.0:0 (or [::]:0), so the State column, worded in the computer's own
    language, is not needed.
    """
    found = set()
    for line in netstat_text.splitlines():
        parts = line.split()
        if len(parts) == 5 and parts[0] == "TCP" and parts[2] in ("0.0.0.0:0", "[::]:0"):
            port = parts[1].rsplit(":", 1)[-1]
            if port.isdigit() and int(port) in ports:
                found.add(int(parts[4]))
    return found


def program_name(process_id):
    """Take a process id; return its program's file name in lower case, such as 'node.exe', or '' if it has ended."""
    listing = subprocess.run(["tasklist", "/FI", f"PID eq {process_id}", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True).stdout.strip()
    return listing.split('","')[0].strip('"').lower() if listing.startswith('"') else ""


def stop_servers():
    """Stop the API and the website wherever they were started (this command, the tests or by hand): the programs
    listening on API_PORT and WEB_PORT, if they are Python or Node. Return the ids of the processes stopped."""
    netstat = subprocess.run(["netstat", "-ano"], capture_output=True, text=True).stdout
    stopped = []
    for process_id in sorted(listening_processes(netstat, (config.API_PORT, config.WEB_PORT))):
        name = program_name(process_id)
        if name in SERVER_PROGRAMS:
            subprocess.run(["taskkill", "/PID", str(process_id), "/T", "/F"], capture_output=True)
            logger.info("Stopped %s (process %s).", name, process_id)
            stopped.append(process_id)
        elif name:
            logger.warning("Left %s (process %s) running: it is not the API or the website.", name, process_id)
    return stopped


def stop_database():
    """Remove the database container. Its data volume stays (no -v), so the next start is quick."""
    docker = program("docker", "Install Docker Desktop, open it and wait for 'Engine running'.")
    if subprocess.run([docker, "compose", "down"], cwd=config.PROJECT_ROOT).returncode != 0:
        raise DemoError("Docker could not stop the database: open Docker Desktop, wait for 'Engine running', then "
                        "run this again.")


def stop_everything():
    """Stop the API and the website, then remove the database container; its data stays."""
    if not stop_servers():
        logger.info("The API and the website were not running.")
    stop_database()
    logger.info("Everything is stopped. The database's data is kept, so the next start is quick.")


def main(check=False, open_browser=True):
    """Start everything the demonstration needs; with check, confirm it answers and stop again."""
    started = []
    try:
        start_database()
        ensure_results()
        node = program("node", "Install Node.js (LTS) from https://nodejs.org, then run this again.")
        build_website(node)
        started = start_servers(node)
        logger.info("The dashboard is running at %s (data to %s). The API's documentation: %s/docs",
                    WEB_URL, config.LAST_MONTH, API_URL)
        if check:
            logger.info("Check passed: the database, the API and the website all answer.")
            return
        if open_browser:
            webbrowser.open(WEB_URL)
        logger.info("Press Ctrl+C to stop.")
        while all(process.poll() is None for process in started):
            time.sleep(1)
        logger.warning("A server stopped by itself; stopping the others.")
    except KeyboardInterrupt:
        logger.info("Stopping...")
    finally:
        stop(started)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start the database, the API and the website for a demonstration.")
    parser.add_argument("--check", action="store_true", help="start everything, confirm it answers, then stop")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    parser.add_argument("--stop", action="store_true",
                        help="stop the API and the website, then remove the database container (its data stays)")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        if arguments.stop:
            stop_everything()
        else:
            main(check=arguments.check, open_browser=not arguments.no_browser)
    except DemoError as error:
        logger.error("%s", error)
        sys.exit(1)

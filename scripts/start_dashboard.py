# Starts and stops the database, the API and the website, for start_fyp1.bat and stop_fyp1.bat.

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
SERVER_PROGRAMS = ("python.exe", "node.exe")


class DashboardError(Exception):
    pass


def program(name, advice):
    path = shutil.which(name)
    if path is None:
        raise DashboardError(f"{name} was not found. {advice}")
    return path


def start_database():
    docker = program("docker", "Install Docker Desktop, open it and wait for 'Engine running'.")
    if subprocess.run([docker, "compose", "up", "-d", "--wait"], cwd=config.PROJECT_ROOT).returncode != 0:
        raise DashboardError(f"Docker could not start the database. {config.DATABASE_HELP}")
    db.check_connection()


def results_are_current():
    engine = db.get_engine()
    try:
        with engine.connect() as connection:
            latest = db.read_latest_run(connection)
    except OperationalError:
        return False
    finally:
        engine.dispose()
    return latest is not None and latest["data_last_month"] == config.LAST_MONTH


def ensure_results():
    if results_are_current():
        logger.info("The database holds the results for data to %s.", config.LAST_MONTH)
        return
    logger.info("The database has no results for data to %s: running the pipeline (a few minutes)...",
                config.LAST_MONTH)
    subprocess.run([sys.executable, "-m", "scripts.run_pipeline"], cwd=config.PROJECT_ROOT, check=True)


def build_website(node):
    if not VITE.exists():
        npm = program("npm", "Install Node.js (LTS) from https://nodejs.org, then run this again.")
        logger.info("Installing the website's libraries (once per computer)...")
        subprocess.run([npm, "ci", "--prefix", str(WEB_DIR)], check=True)
    logger.info("Building the website...")
    subprocess.run([node, str(VITE), "build", str(WEB_DIR), "--config", str(WEB_DIR / "vite.config.js"),
                    "--logLevel", "warn"], check=True)


def answers(url, timeout=2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200
    except OSError:
        return False


def wait_until_answers(url, process=None, seconds=config.SERVER_START_TIMEOUT_SECONDS):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if answers(url):
            return
        if process is not None and process.poll() is not None:
            raise DashboardError(f"The server for {url} stopped while starting: run stop_fyp1.bat, then start again.")
        time.sleep(0.5)
    raise DashboardError(f"{url} did not answer within {seconds} seconds: run stop_fyp1.bat, then start again.")


def start_servers(node):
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
    wait_until_answers(f"{WEB_URL}/api/meta")
    return started


def stop(processes):
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


def listening_processes(netstat_text, ports):
    found = set()
    for line in netstat_text.splitlines():
        parts = line.split()
        if len(parts) == 5 and parts[0] == "TCP" and parts[2] in ("0.0.0.0:0", "[::]:0"):
            port = parts[1].rsplit(":", 1)[-1]
            if port.isdigit() and int(port) in ports:
                found.add(int(parts[4]))
    return found


def program_name(process_id):
    listing = subprocess.run(["tasklist", "/FI", f"PID eq {process_id}", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True).stdout.strip()
    return listing.split('","')[0].strip('"').lower() if listing.startswith('"') else ""


def stop_servers():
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
    docker = program("docker", "Install Docker Desktop, open it and wait for 'Engine running'.")
    if subprocess.run([docker, "compose", "down"], cwd=config.PROJECT_ROOT).returncode != 0:
        raise DashboardError("Docker could not stop the database: open Docker Desktop, then run this again.")


def stop_everything():
    if not stop_servers():
        logger.info("The API and the website were not running.")
    stop_database()
    logger.info("Everything is stopped. The data in the database is kept.")


def main(check=False, open_browser=True):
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
        logger.warning("A server stopped, so the other one is stopped too.")
    except KeyboardInterrupt:
        logger.info("Stopping...")
    finally:
        stop(started)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start the database, the API and the website.")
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
    except DashboardError as error:
        logger.error("%s", error)
        sys.exit(1)

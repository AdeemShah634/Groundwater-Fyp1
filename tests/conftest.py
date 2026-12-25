# Shared by the tests: the saved backtest, the test database, the browser and the running website.

import csv

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright
from sqlalchemy.engine import make_url

from core import config, db
from scripts import start_dashboard

TEST_DATABASE_NAME = "groundwater_test"


# The saved backtest as plain numbers, so the tests can work out every score by hand.
@pytest.fixture(scope="session")
def saved_backtest():
    rows = []
    with open(config.BACKTEST_CSV, encoding="utf-8", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            ahead, actual = int(row["horizon_month"]), float(row["actual_mm"])
            has_range = row["lower_mm"] != ""
            rows.append({
                "district": int(row["district_id"]), "model": row["model"], "origin": row["origin"],
                "month": row["month"], "ahead": ahead, "year": (ahead + 11) // 12, "step": (ahead + 2) // 3,
                "group": "choosing" if row["origin"] in config.TUNING_ORIGINS else "reporting",
                "predicted": float(row["predicted_mm"]), "actual": actual,
                "inside": float(row["lower_mm"]) <= actual <= float(row["upper_mm"]) if has_range else None})
    return rows


@pytest.fixture(scope="session")
def database_url():
    return make_url(db.read_database_url()).set(database=TEST_DATABASE_NAME)


@pytest.fixture(scope="session")
def edge():
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="msedge")
        except PlaywrightError as error:
            pytest.skip(f"Microsoft Edge could not be started: {error.message.splitlines()[0]}")
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def site():
    try:
        node = start_dashboard.program("node", "Install Node.js (LTS) to run the website's tests.")
    except start_dashboard.DashboardError as error:
        pytest.skip(str(error))
    start_dashboard.build_website(node)
    started = start_dashboard.start_servers(node)
    yield start_dashboard.WEB_URL
    start_dashboard.stop(started)

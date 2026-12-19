import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from scripts import start_dashboard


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

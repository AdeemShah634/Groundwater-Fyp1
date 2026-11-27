"""Fixtures shared by the website's browser tests (tests/test_web_*.py).

Playwright drives the installed Microsoft Edge without a window. The website is built first, as the demonstration
does (step A5); the API and the website are started only if they are not running already, and what was started is
stopped at the end of the test run. On a computer without Edge or Node.js the browser tests are skipped and say why.
"""

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from scripts import start_demo


@pytest.fixture(scope="session")
def edge():
    """Start Microsoft Edge without a window, before anything is built; skip on a computer without Edge."""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="msedge")
        except PlaywrightError as error:
            pytest.skip(f"Microsoft Edge could not be started: {error.message.splitlines()[0]}")
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def site():
    """Build the website and start the API and the website unless they run already; return the website's address."""
    try:
        node = start_demo.program("node", "Install Node.js (LTS) to run the website's tests.")
    except start_demo.DemoError as error:
        pytest.skip(str(error))
    start_demo.build_website(node)
    started = start_demo.start_servers(node)
    yield start_demo.WEB_URL
    start_demo.stop(started)

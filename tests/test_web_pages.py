# Tests the four pages in a real browser, on a laptop and on a phone.

import json
import re
import urllib.request

import pandas as pd
import pytest
from playwright.sync_api import expect

from core import config

SCREENS = {"laptop": {"width": 1440, "height": 900}, "phone": {"width": 390, "height": 844}}
# Address: name of the tab, heading of the page and number of charts.
PAGES = {
    "#/overview": ("Overview", config.PROJECT_TITLE, 0),
    "#/dataset": ("Dataset Explorer", "Dataset Explorer", 2),
    "#/models": ("Model comparison", "Model Comparison & Validation", 3),
    "#/about": ("About", "About & data sources", 0),
}
QUETTA, SOHBATPUR = 28, 32


def api(site, address):
    with urllib.request.urlopen(f"{site}{address}", timeout=30) as response:
        return json.load(response)


def signed(value, digits):
    text = f"{abs(value):.{digits}f}"
    return text if float(text) == 0 else f"{'−' if value < 0 else '+'}{text}"


@pytest.fixture
def open_page(edge, site):
    pages = []

    def opener(address, screen="laptop"):
        page = edge.new_page(viewport=SCREENS[screen])
        page.problems = []
        page.on("console", lambda message: message.type == "error" and page.problems.append(message.text))
        page.on("pageerror", lambda error: page.problems.append(str(error)))
        pages.append(page)
        page.goto(f"{site}/{address}")
        expect(page.get_by_role("heading", level=1)).to_be_visible()
        return page

    yield opener
    for page in pages:
        page.close()


@pytest.mark.parametrize("screen", SCREENS)
@pytest.mark.parametrize("address", PAGES)
def test_pages_open_without_errors(open_page, address, screen):
    _, heading, charts = PAGES[address]
    page = open_page(address, screen)
    expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
    expect(page.locator("canvas")).to_have_count(charts)
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.problems == []


@pytest.mark.parametrize("screen", SCREENS)
def test_every_tab_opens_its_page(open_page, screen):
    page = open_page("", screen)
    tabs = page.get_by_role("navigation", name="Pages")
    for tab, heading, _ in PAGES.values():
        tabs.get_by_role("link", name=tab, exact=True).click()
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
    assert page.problems == []


def test_overview_matches_the_api(open_page, site):
    below = api(site, "/api/dataset")["below_long_term"]
    page = open_page("#/overview")
    expect(page.locator(".headline-text")).to_contain_text(f"{below} of 35 districts")
    expect(page.locator(".study-area path")).to_have_count(35)


def test_district_table_matches_the_api(open_page, site):
    districts = api(site, "/api/dataset")["districts"]
    rows = open_page("#/dataset").locator(".dataset-table tbody tr")
    expect(rows).to_have_count(35)
    for row, district in zip(rows.all(), districts):
        slope = signed(district["trend"]["sen_slope_mm_per_year"], 2)
        word = {"−": "Falling", "+": "Rising"}.get(slope[0], "Neutral")
        demand = district["demand"]
        estimated = " (estimated)" if demand["tubewells_estimated"] else ""
        assert [cell.strip() for cell in row.locator("td").all_inner_texts()] == [
            district["name"], f"{district['latest_mm']:.1f}", signed(district["difference_mm"], 1), f"{slope} {word}",
            f"{demand['population_2023']:,}", f"{demand['tubewells_total']:,}{estimated}"]


def test_demand_card_matches_the_api(open_page, site):
    district = api(site, "/api/dataset")["districts"][SOHBATPUR - 1]
    page = open_page(f"#/dataset?district={SOHBATPUR}")
    card = page.locator("section.card", has=page.get_by_role("heading", name="Demand · Sohbatpur"))
    expect(card.locator(".fact-value")).to_have_text([f"{district['demand']['population_2023']:,}", "45estimated"])
    expect(card.locator(".callout")).to_have_text(district["notes"])


def test_choosing_a_district_works(open_page):
    page = open_page(f"#/dataset?district={QUETTA}")
    expect(page.locator(".explorer-name")).to_have_text("Quetta")
    page.get_by_role("searchbox").fill("awa")
    expect(page.locator(".dataset-table tbody tr")).to_have_count(1)
    page.locator(".dataset-table").get_by_role("button", name="Awaran", exact=True).click()
    expect(page.locator(".explorer-name")).to_have_text("Awaran")
    page = open_page(f"#/models?district={QUETTA}")
    forecast = page.get_by_role("heading", name=re.compile("forecast for the next 5 years"))
    expect(forecast).to_contain_text("Quetta")
    page.locator("select").select_option("1")
    expect(forecast).to_contain_text("Awaran")


def test_both_downloads_work(open_page):
    page = open_page("#/dataset")
    for name, path in (("monthly", config.COMBINED_CSV), ("demand", config.DEMAND_CSV)):
        with page.expect_download() as download:
            page.get_by_role("link", name=f"Download {name} data (CSV)").click()
        assert download.value.suggested_filename == config.DOWNLOAD_NAMES[name]
        assert len(pd.read_csv(download.value.path())) == len(pd.read_csv(path))


def test_method_scores_match_the_api(open_page, site):
    groups = api(site, "/api/model-accuracy")["groups"]
    tables = open_page("#/models").locator(".score-tables table")
    expect(tables).to_have_count(2)
    for table, group in zip(tables.all(), groups):
        for row, model in zip(table.locator("tbody tr").all(), group["models"], strict=True):
            expect(row.locator("td")).to_contain_text([f"{model['score_mm']:.2f}", f"{model['mae_mm']:.2f}",
                                                       f"{model['district_wins']} of 35"])


def test_h_matches_the_api(open_page, site):
    months = api(site, "/api/model-accuracy")["reliable_horizon"]["horizon_months"]
    page = open_page(f"#/models?district={QUETTA}")
    card = page.get_by_role("region", name="Reliable horizon")
    expect(card.locator(".headline-text")).to_have_text(f"H = {months} months")
    expect(page.get_by_role("img", name=re.compile(f"dashed line marks H = {months} months"))).to_be_visible()


def test_pages_explain_the_numbers(open_page):
    for address in ("#/dataset", "#/models"):
        note = open_page(address).locator(".chart-source", has_text="GRACE")
        expect(note).to_contain_text("not the depth of water in a well")
    page = open_page("#/about")
    card = page.locator("section.card", has=page.get_by_role("heading", name="How to read the numbers"))
    expect(card.locator("li")).to_have_count(3)


def test_about_lists_five_sources(open_page):
    sources = open_page("#/about").locator(".sources li")
    expect(sources).to_have_count(5)
    for source in sources.all():
        assert source.get_by_role("link").count() >= 1

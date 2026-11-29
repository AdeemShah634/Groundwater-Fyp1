"""The website's four pages in a real browser (steps F1 and F2): Overview, Dataset Explorer, Model Comparison &
Validation and About, and the tabs between them. Playwright drives the installed Microsoft Edge without a window; the
browser and the website come from tests/conftest.py. Every number the tests look for is read from the API, so the
tests stay right when the data change.
"""

import datetime
import json
import math
import re
import urllib.request

import pytest
from playwright.sync_api import expect

from core import config

LAPTOP = {"width": 1440, "height": 900}
EXAMPLE_ID = 28  # Quetta, as in the demo guide
TABS = ["Overview", "Dataset Explorer", "Model comparison", "About"]
DATASET_TITLE = "Dataset Explorer"
MODELS_TITLE = "Model Comparison & Validation"
ABOUT_TITLE = "About & data sources"


def api(site, path):
    """Take the website's address and an API address; return the API's answer (the website passes /api/ on)."""
    with urllib.request.urlopen(f"{site}{path}", timeout=30) as response:
        return json.load(response)


def month_label(month):
    """Take a month 'YYYY-MM'; return it as the website writes it, 'May 2017'."""
    return datetime.date.fromisoformat(f"{month}-01").strftime("%b %Y")


def score(group, model):
    """Take a group of cut-offs and a model from the API; return the model's score row in that group."""
    return next(item for item in group["models"] if item["model"] == model["model"])


@pytest.fixture
def open_page(edge, site):
    """Return a function that opens an address of the website at laptop size and waits for a page heading; every page
    it opened is closed afterwards. Console errors are kept in page_errors."""
    pages = []

    def opener(address, heading):
        page = edge.new_page(viewport=LAPTOP)
        page.page_errors = []
        page.on("console", lambda message: message.type == "error" and page.page_errors.append(message.text))
        pages.append(page)
        page.goto(f"{site}/{address}")
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        return page

    yield opener
    for page in pages:
        page.close()


# --- The tabs and the Overview ---

def test_the_start_page_is_the_overview_and_each_tab_opens_its_page_without_errors(open_page, site):
    meta = api(site, "/api/meta")
    page = open_page("", meta["title"])
    tabs = page.get_by_role("navigation", name="Pages").get_by_role("link")
    expect(tabs).to_have_text(TABS)
    expect(tabs.first).to_have_attribute("aria-current", "page")
    for tab, heading in (("Dataset Explorer", DATASET_TITLE), ("Model comparison", MODELS_TITLE),
                         ("About", ABOUT_TITLE), ("Overview", meta["title"])):
        tabs.filter(has_text=tab).click()
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
    assert page.page_errors == []


def test_the_overview_counts_the_districts_below_their_long_term_average_as_the_api_does(open_page, site):
    meta = api(site, "/api/meta")
    data = api(site, "/api/dataset")
    page = open_page("#/overview", meta["title"])
    expect(page.locator(".headline-text")).to_contain_text(
        f"{data['below_long_term']} of {len(data['districts'])} districts are below their long-term average")
    expect(page.locator(".study-area path")).to_have_count(len(data["districts"]))
    page.get_by_role("link", name="Dataset Explorer →").click()  # A deliverable opens the page that shows it
    expect(page.get_by_role("heading", name=DATASET_TITLE, exact=True)).to_be_visible()


# --- The Dataset Explorer ---

def test_the_dataset_explorer_shows_the_chosen_district_and_every_district_in_its_table(open_page, site):
    data = api(site, "/api/dataset")
    page = open_page(f"#/dataset?district={EXAMPLE_ID}", DATASET_TITLE)
    expect(page.locator(".explorer-name")).to_have_text(data["districts"][EXAMPLE_ID - 1]["name"])
    expect(page.locator("figcaption", has_text="Groundwater storage")).to_be_visible()
    rows = page.locator(".dataset-table tbody tr")
    expect(rows).to_have_count(len(data["districts"]))
    search = page.get_by_role("searchbox", name="Search the districts")
    search.fill("kill")
    expect(rows).to_have_count(sum("kill" in row["name"].lower() for row in data["districts"]))
    search.fill("")
    first = data["districts"][0]  # Choosing a district in the table opens it at the top of the page
    page.locator(".dataset-table").get_by_role("button", name=first["name"], exact=True).click()
    expect(page.locator(".explorer-name")).to_have_text(first["name"])
    expect(page).to_have_url(re.compile(rf"#/dataset\?district={first['district_id']}$"))
    assert page.page_errors == []


def test_the_download_buttons_give_the_two_csv_files(open_page):
    page = open_page("#/dataset", DATASET_TITLE)
    for button, name in (("Download the months (CSV)", config.DOWNLOAD_NAMES["monthly"]),
                         ("Download the demand figures (CSV)", config.DOWNLOAD_NAMES["demand"])):
        with page.expect_download() as download:
            page.get_by_role("link", name=button).click()
        assert download.value.suggested_filename == name


# --- Model Comparison & Validation ---

def test_the_comparison_tables_name_every_method_in_plain_words_with_the_api_scores(open_page, site):
    meta = api(site, "/api/meta")
    comparison = api(site, "/api/model-accuracy")
    page = open_page("#/models", MODELS_TITLE)
    tables = page.locator(".score-tables table")
    expect(tables).to_have_count(len(comparison["groups"]))  # One per group of cut-offs, the choosing ones first
    for table, group in zip(tables.all(), comparison["groups"]):
        expect(table.locator("caption")).to_contain_text(month_label(group["cutoffs"][0]))
        rows = table.locator("tbody tr")
        expect(rows).to_have_count(len(meta["models"]))
        for row, model in zip(rows.all(), meta["models"]):
            expect(row.get_by_role("rowheader")).to_contain_text(model["plain_label"])
            expect(row).to_contain_text(f"{score(group, model)['score_mm']:.2f}")
            expect(row).to_contain_text(f"{score(group, model)['district_wins']} of {group['districts']}")
        expect(rows.filter(has_text="model shown")).to_have_count(1)
        expect(table).not_to_contain_text("yardstick")
    expect(page.get_by_text("Simple guesses are the bar a real model must beat.")).to_be_visible()


def test_the_short_summary_lines_carry_the_api_numbers(open_page, site):
    meta = api(site, "/api/meta")
    choosing, reporting = api(site, "/api/model-accuracy")["groups"]
    shown = next(model for model in meta["models"] if model["is_model_shown"])
    rival = next(model for model in meta["models"] if not model["is_model_shown"] and not model["is_yardstick"])

    def against(group):
        """The model shown's error against its rival's, in whole per cent, as the page rounds it."""
        mine, theirs = score(group, shown)["score_mm"], score(group, rival)["score_mm"]
        return f"{math.floor(abs(theirs - mine) / theirs * 100 + 0.5)}% {'lower' if mine < theirs else 'higher'}"

    def years(group):
        return f"{group['cutoffs'][0][:4]}-{group['cutoffs'][-1][:4]}"

    page = open_page("#/models", MODELS_TITLE)
    expect(page.get_by_role("region", name="Summary")).to_contain_text(
        f"{shown['label']}'s typical error was {against(choosing)} than {rival['label']}'s on the first test period "
        f"and {against(reporting)} on the second.")
    expect(page.get_by_text(f"Test dates: {years(choosing)} to set up the models, {years(reporting)} for the final "
                            "score.")).to_be_visible()
    expect(page.locator(".callout")).to_contain_text(
        f"{shown['label']} has the lowest error in {score(reporting, shown)['district_wins']} of "
        f"{reporting['districts']} districts on the reporting cut-offs")
    # The details for experts and the cut-off timeline stay in docs/reports, not on the page (step F2)
    expect(page.get_by_text("Details for experts")).to_have_count(0)
    expect(page.locator(".timeline")).to_have_count(0)


def test_the_forecast_of_the_model_shown_is_drawn_with_its_note(open_page, site):
    meta = api(site, "/api/meta")
    shown = next(model for model in meta["models"] if model["is_model_shown"])
    page = open_page(f"#/models?district={EXAMPLE_ID}", MODELS_TITLE)
    expect(page.get_by_role("heading", name=f"{shown['label']}'s forecast for the next "
                                            f"{meta['horizon_months'] // 12} years")).to_be_visible()
    expect(page.get_by_role("img", name=re.compile(r"monthly groundwater storage in mm, real from"))).to_be_visible()
    expect(page.get_by_text("The range is what matters")).to_be_visible()
    assert page.page_errors == []


def test_the_district_list_is_in_the_forecast_card_and_changes_its_district(open_page, site):
    other = next(district for district in api(site, "/api/districts") if district["district_id"] != EXAMPLE_ID)
    page = open_page(f"#/models?district={EXAMPLE_ID}", MODELS_TITLE)
    card = page.locator("section.card", has=page.get_by_role("heading", name=re.compile("forecast for the next")))
    expect(page.locator("select")).to_have_count(1)  # The page's one district list, inside the forecast card
    card.locator("select").select_option(str(other["district_id"]))
    expect(card.get_by_role("heading")).to_contain_text(other["name"])
    expect(page.get_by_text("Past forecasts against what really happened")).to_have_count(0)
    assert page.page_errors == []


# --- About ---

def test_the_about_page_lists_every_source_with_its_links_and_the_limitations(open_page, site):
    meta = api(site, "/api/meta")
    page = open_page("#/about", ABOUT_TITLE)
    sources = page.locator(".sources li")
    expect(sources).to_have_count(len(meta["sources"]))
    for item, source in zip(sources.all(), meta["sources"]):
        expect(item).to_contain_text(source["name"])
        for link in source["links"]:
            expect(item.get_by_role("link", name=link["label"])).to_have_attribute("href", link["url"])
    for topic in ("coverage", "stored_water", "consistent_with", "snapshots"):
        expect(page.locator(".limitations")).to_contain_text(meta["notes"][topic])
    expect(page.locator(".pipeline li")).to_have_count(4)

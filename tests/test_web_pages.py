import datetime
import json
import math
import re
import urllib.request

import pytest
from playwright.sync_api import expect

from core import config

LAPTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}
EXAMPLE_ID = 28
TABS = ["Overview", "Dataset Explorer", "Model comparison", "About"]
DATASET_TITLE = "Dataset Explorer"
MODELS_TITLE = "Model Comparison & Validation"
ABOUT_TITLE = "About & data sources"
TABLE_COLUMNS = ["District", "{month} (mm)", "Against long term average (mm)", "Trend (mm/year)", "Population",
                 "Tubewells"]
FOOTER = "Source: NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS, FAO GAUL 2024."
GROUNDWATER_SOURCE = re.compile(r"Source: NASA GLDAS-2\.2 GRACE-DA\.$")
PRODUCER_LINKS = {
    "NASA GLDAS-2.2 CLSM GRACE-DA": [("NASA dataset page",
                                      "https://www.earthdata.nasa.gov/data/catalog/ges-disc-gldas-clsm025-da1-d-2.2")],
    "CHIRPS": [("CHIRPS dataset page", "https://www.chc.ucsb.edu/data/chirps")],
}
P_VALUE = re.compile(r"\bp\s*[<>=≤≥]|\bp[\s-]?values?\b", re.IGNORECASE)
REMOVED_TEXT = re.compile(
    r"Below means|7 newest|overconfident|corrected test|single snapshots|GRACE-FO|on the floor|more than 20%"
    r"|Limitations|blocks of|yardstick|simple guess|middle district|28 km"
    r"|water table|chosen after|cut-off|seasonal\-naive|last updated|\(weak\)|long-term|test errors",
    re.IGNORECASE)
SETTINGS = (config.PROJECT_ROOT / "web" / "src" / "settings.js").read_text(encoding="utf-8")
RECORD_CHART_PLACES = """() => {
    window.chartPlaces = [];
    const draw = CanvasRenderingContext2D.prototype.fillText;
    CanvasRenderingContext2D.prototype.fillText = function (text, x, y, ...rest) {
        const place = this.getTransform().transformPoint(new DOMPoint(x, y));
        window.chartPlaces.push({ text: String(text), x: place.x / window.devicePixelRatio,
                                  width: this.measureText(text).width, chart: this.canvas.getAttribute("aria-label") });
        return draw.call(this, text, x, y, ...rest);
    };
}"""
RECORD_CHART_TEXT = """
    window.chartText = new Set();
    const draw = CanvasRenderingContext2D.prototype.fillText;
    CanvasRenderingContext2D.prototype.fillText = function (text, ...rest) {
        window.chartText.add(String(text));
        return draw.call(this, text, ...rest);
    };
"""


def api(site, path):
    with urllib.request.urlopen(f"{site}{path}", timeout=30) as response:
        return json.load(response)


def month_label(month):
    return datetime.date.fromisoformat(f"{month}-01").strftime("%b %Y")


def month_name(month):
    return datetime.date.fromisoformat(f"{month}-01").strftime("%B %Y")


def signed(value, digits):
    text = f"{abs(value):.{digits}f}"
    return text if float(text) == 0 else ("−" if value < 0 else "+") + text


def trend_word(trend):
    slope = trend["sen_slope_mm_per_year"]
    if float(f"{abs(slope):.2f}") == 0:
        return "Neutral"
    return "Falling" if slope < 0 else "Rising"


def every_text_shown(page):
    for chart in page.locator("canvas").all():
        chart.scroll_into_view_if_needed()
        box = chart.bounding_box()
        for share in (0.2, 0.5, 0.8):
            chart.hover(position={"x": box["width"] * share, "y": box["height"] / 2})
            page.wait_for_timeout(50)
    return page.evaluate("""() => [
        document.body.innerText,
        ...window.chartText,
        ...[...document.querySelectorAll("[title], [aria-label]")].flatMap(
            (item) => [item.getAttribute("title"), item.getAttribute("aria-label")].filter(Boolean)),
    ]""")


def score(group, model):
    return next(item for item in group["models"] if item["model"] == model["model"])


def shown_in_bar(nav, name):
    return nav.evaluate(
        """(bar, name) => {
            const tab = [...bar.querySelectorAll("a")].find((link) => link.textContent === name);
            const edges = bar.getBoundingClientRect(), box = tab.getBoundingClientRect();
            return box.left >= edges.left - 1 && box.right <= edges.right + 1;
        }""",
        name,
    )


@pytest.fixture
def open_page(edge, site):
    pages = []

    def opener(address, heading, viewport=LAPTOP):
        page = edge.new_page(viewport=viewport)
        page.page_errors = []
        page.on("console", lambda message: message.type == "error" and page.page_errors.append(message.text))
        page.add_init_script(RECORD_CHART_TEXT)
        pages.append(page)
        page.goto(f"{site}/{address}")
        expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        return page

    yield opener
    for page in pages:
        page.close()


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


def test_on_a_phone_the_tab_bar_marks_the_side_that_hides_more_tabs(open_page, site):
    page = open_page("", api(site, "/api/meta")["title"], viewport=PHONE)
    nav = page.get_by_role("navigation", name="Pages")
    more_left, more_right = page.locator(".tabs-more-left"), page.locator(".tabs-more-right")
    expect(more_right).to_be_visible()
    expect(more_left).to_be_hidden()
    assert not shown_in_bar(nav, "About")
    more_right.click()
    expect(more_right).to_be_hidden()
    expect(more_left).to_be_visible()
    assert shown_in_bar(nav, "About")
    nav.get_by_role("link", name="About").click()
    expect(page.get_by_role("heading", name=ABOUT_TITLE, exact=True)).to_be_visible()
    more_left.click()
    expect(more_left).to_be_hidden()
    expect(more_right).to_be_visible()
    assert shown_in_bar(nav, "Overview")
    nav.get_by_role("link", name="About").focus()
    expect(more_left).to_be_visible()
    expect(more_right).to_be_hidden()
    assert shown_in_bar(nav, "About")
    assert page.page_errors == []


def test_on_a_phone_the_open_page_tab_is_never_under_a_fade(open_page, site):
    for address, heading in (("", api(site, "/api/meta")["title"]), ("#/dataset", DATASET_TITLE),
                             ("#/models", MODELS_TITLE), ("#/about", ABOUT_TITLE)):
        page = open_page(address, heading, viewport=PHONE)
        page.wait_for_function("""() => {
            const tab = document.querySelector(".tab-active").getBoundingClientRect();
            return [...document.querySelectorAll(".tabs-more")]
                .filter((mark) => getComputedStyle(mark).visibility === "visible")
                .map((mark) => mark.getBoundingClientRect())
                .every((fade) => tab.right <= fade.left + 1 || tab.left >= fade.right - 1);
        }""", timeout=5000)
        assert page.page_errors == []


def test_on_a_phone_the_last_page_opened_directly_shows_its_tab_and_only_the_left_mark(open_page):
    page = open_page("#/about", ABOUT_TITLE, viewport=PHONE)
    expect(page.locator(".tabs-more-left")).to_be_visible()
    expect(page.locator(".tabs-more-right")).to_be_hidden()
    assert shown_in_bar(page.get_by_role("navigation", name="Pages"), "About")
    assert page.page_errors == []


def test_on_a_laptop_every_tab_fits_and_no_scroll_mark_shows(open_page, site):
    page = open_page("", api(site, "/api/meta")["title"])
    expect(page.locator(".tabs-more-left")).to_be_hidden()
    expect(page.locator(".tabs-more-right")).to_be_hidden()
    assert all(shown_in_bar(page.get_by_role("navigation", name="Pages"), tab) for tab in TABS)


def test_the_overview_counts_the_districts_below_their_long_term_average_as_the_api_does(open_page, site):
    meta = api(site, "/api/meta")
    data = api(site, "/api/dataset")
    page = open_page("#/overview", meta["title"])
    expect(page.locator(".headline-text")).to_have_text(
        f"{data['below_long_term']} of {len(data['districts'])} districts are below their long term average "
        f"groundwater level ({month_name(data['latest_month'])})")
    expect(page.locator(".study-area path")).to_have_count(len(data["districts"]))
    page.get_by_role("link", name="Dataset Explorer →").click()
    expect(page.get_by_role("heading", name=DATASET_TITLE, exact=True)).to_be_visible()


@pytest.mark.parametrize("viewport", [LAPTOP, PHONE], ids=["laptop", "phone"])
def test_the_overview_has_four_cards_in_one_row_on_a_laptop_and_one_per_row_on_a_phone(open_page, site, viewport):
    meta = api(site, "/api/meta")
    forecasting = [model["label"] for model in meta["models"] if not model["is_yardstick"]]
    yardstick = next(model for model in meta["models"] if model["is_yardstick"])
    page = open_page("#/overview", meta["title"], viewport=viewport)
    cards = page.locator(".overview-cards .summary-card")
    expect(cards.locator(".card-label")).to_have_text(["Districts", "Months", "Datasets", "Models compared"])
    expect(cards.locator(".summary-big").nth(2)).to_have_text(str(len(meta["datasets"])))
    expect(cards.locator(".card-foot").nth(2)).to_have_text(
        f"From {len(meta['sources'])} sources: {' · '.join(meta['datasets'])}")
    expect(cards.locator(".summary-big").nth(3)).to_have_text(str(len(forecasting)))
    expect(cards.locator(".card-foot").nth(3)).to_have_text(
        f"{' and '.join(forecasting)}, plus {yardstick['plain_label']} as a simple baseline")
    boxes = [card.bounding_box() for card in cards.all()]
    if viewport == LAPTOP:
        assert len({round(box["y"]) for box in boxes}) == 1
        assert max(box["width"] for box in boxes) - min(box["width"] for box in boxes) < 1
    else:
        assert len({round(box["x"]) for box in boxes}) == 1
        assert all(above["y"] + above["height"] <= below["y"] for above, below in zip(boxes, boxes[1:]))
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.page_errors == []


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
    first = data["districts"][0]
    page.locator(".dataset-table").get_by_role("button", name=first["name"], exact=True).click()
    expect(page.locator(".explorer-name")).to_have_text(first["name"])
    expect(page).to_have_url(re.compile(rf"#/dataset\?district={first['district_id']}$"))
    assert page.page_errors == []


def test_the_district_table_has_the_six_columns_and_the_api_values_in_all_35_rows(open_page, site):
    data = api(site, "/api/dataset")
    districts = data["districts"]
    columns = [column.format(month=month_label(data["latest_month"])) for column in TABLE_COLUMNS]
    page = open_page("#/dataset", DATASET_TITLE)
    table = page.locator(".dataset-table")
    headings = [re.sub(r"\s*[▲▼↕]$", "", text) for text in table.locator("thead th").all_inner_texts()]
    assert [heading.lower() for heading in headings] == [column.lower() for column in columns]
    rows = [[cell.strip() for cell in row.locator("td").all_inner_texts()] for row in table.locator("tbody tr").all()]
    assert len(rows) == len(districts) == 35
    for cells, row in zip(rows, districts):
        slope = row["trend"]["sen_slope_mm_per_year"]
        word = trend_word(row["trend"])
        estimated = " (estimated)" if row["demand"]["tubewells_estimated"] else ""
        assert cells[0] == row["name"]
        assert cells[1:] == [f"{row['latest_mm']:.1f}", signed(row["difference_mm"], 1), f"{signed(slope, 2)} {word}",
                             f"{row['demand']['population_2023']:,}",
                             f"{row['demand']['tubewells_total']:,}{estimated}"], row["name"]
    expect(page.locator("section.card", has=table).locator("p.note")).to_have_count(0)


def test_the_data_quality_card_shows_its_four_facts_without_a_note(open_page, site):
    meta = api(site, "/api/meta")
    districts = api(site, "/api/dataset")["districts"]
    values = sum(row["quality"]["months"] for row in districts)
    page = open_page("#/dataset", DATASET_TITLE)
    card = page.locator("section.card", has=page.locator(".quality-list"))
    expect(card.locator("dt")).to_have_text(["Districts covered", "Period", "Missing groundwater values",
                                             "Missing rainfall values"])
    expect(card.locator("dd")).to_have_text([
        str(len(districts)), f"{month_label(meta['first_month'])} – {month_label(meta['last_month'])}",
        f"{sum(row['quality']['missing_groundwater'] for row in districts)} of {values:,}",
        f"{sum(row['quality']['missing_rainfall'] for row in districts)} of {values:,}"])
    expect(card.locator(".note")).to_have_count(0)


@pytest.mark.parametrize("name", ["Quetta", "Sibi", "Sohbatpur"])
def test_the_demand_card_shows_population_and_tubewells_only(open_page, site, name):
    row = next(row for row in api(site, "/api/dataset")["districts"] if row["name"] == name)
    demand = row["demand"]
    page = open_page(f"#/dataset?district={row['district_id']}", DATASET_TITLE)
    card = page.locator("section.card", has=page.get_by_role("heading", name=f"Demand · {name}"))
    expect(card.locator(".fact-label")).to_have_text(["Population 2023", "Tubewells 2024"])
    expect(card.locator(".fact-value")).to_have_text([
        f"{demand['population_2023']:,}",
        f"{demand['tubewells_total']:,}{'estimated' if demand['tubewells_estimated'] else ''}"])
    expect(card.locator(".callout")).to_have_text([note for note in row["notes"] if "ownership" not in note])
    expect(card.locator(".note")).to_have_text("Source: PBS Census 2023 (Table 1), Agricultural Census 2024 (Table 8.11).")
    expect(card).not_to_contain_text(re.compile("people per km²|per 100 km²|owned|ownership", re.IGNORECASE))


def test_the_card_and_the_charts_legend_show_the_trend_word_of_each_kind(open_page, site):
    districts = api(site, "/api/dataset")["districts"]
    for word, row in {trend_word(row["trend"]): row for row in districts}.items():
        page = open_page(f"#/dataset?district={row['district_id']}", DATASET_TITLE)
        expect(page.locator(".explorer-charts canvas")).to_have_count(2)
        slope = signed(row["trend"]["sen_slope_mm_per_year"], 2)
        fact = page.locator(".fact", has_text="Sen's slope")
        expect(fact.locator(".fact-value")).to_have_text(f"{slope} mm/year")
        expect(fact.locator(".fact-sub")).to_have_text(word)
        assert f"Trend (Sen's slope): {slope} mm/year, {word}" in every_text_shown(page), row["name"]


def test_no_page_shows_a_p_value_in_its_text_its_charts_or_its_tooltips(open_page, site):
    for address, heading, charts in (("#/overview", api(site, "/api/meta")["title"], 0),
                                     (f"#/dataset?district={EXAMPLE_ID}", DATASET_TITLE, 2),
                                     (f"#/models?district={EXAMPLE_ID}", MODELS_TITLE, 3), ("#/about", ABOUT_TITLE, 0)):
        page = open_page(address, heading)
        expect(page.locator("canvas")).to_have_count(charts)
        shown = every_text_shown(page)
        assert len(shown) > charts * 10, address
        assert not [text for text in shown if P_VALUE.search(text)], address


def test_no_page_shows_the_explanations_taken_off_the_dashboard(open_page, site):
    for address, heading, charts in (("#/overview", api(site, "/api/meta")["title"], 0),
                                     (f"#/dataset?district={EXAMPLE_ID}", DATASET_TITLE, 2),
                                     (f"#/models?district={EXAMPLE_ID}", MODELS_TITLE, 3), ("#/about", ABOUT_TITLE, 0)):
        page = open_page(address, heading)
        expect(page.locator("canvas")).to_have_count(charts)
        assert not [text for text in every_text_shown(page) if REMOVED_TEXT.search(text)], address


def test_the_download_buttons_give_the_two_csv_files(open_page):
    page = open_page("#/dataset", DATASET_TITLE)
    for button, name in (("Download monthly data (CSV)", config.DOWNLOAD_NAMES["monthly"]),
                         ("Download demand data (CSV)", config.DOWNLOAD_NAMES["demand"])):
        with page.expect_download() as download:
            page.get_by_role("link", name=button).click()
        assert download.value.suggested_filename == name


def test_the_comparison_tables_name_every_method_with_the_api_scores(open_page, site):
    meta = api(site, "/api/meta")
    comparison = api(site, "/api/model-accuracy")
    yardstick = next(model for model in meta["models"] if model["is_yardstick"])
    page = open_page("#/models", MODELS_TITLE)
    tables = page.locator(".score-tables table")
    expect(tables).to_have_count(len(comparison["groups"]))
    for table, group, period in zip(tables.all(), comparison["groups"], ("First", "Second")):
        expect(table.locator("caption")).to_have_text(
            f"{period} test period, {month_label(group['cutoffs'][0])}–{group['cutoffs'][-1][:4]}")
        expect(table.locator("thead th")).to_have_text(["Method", "Typical error, RMSE (mm)", "MAE (mm)",
                                                        "Districts won"])
        rows = table.locator("tbody tr")
        expect(rows).to_have_count(len(meta["models"]))
        for row, model in zip(rows.all(), meta["models"]):
            item = score(group, model)
            cells = row.locator("td")
            expect(row.get_by_role("rowheader")).to_contain_text(model["plain_label"])
            expect(cells).to_have_text([re.compile("^" + re.escape(f"{item['score_mm']:.2f}")),
                                        re.compile("^" + re.escape(f"{item['mae_mm']:.2f}")),
                                        f"{item['district_wins']} of {group['districts']}"])
            lowest = [item[key] == min(other[key] for other in group["models"]) for key in ("score_mm", "mae_mm")]
            assert ["best" in cells.nth(index).get_attribute("class") for index in (0, 1)] == lowest, model["model"]
        expect(rows.filter(has_text="model shown")).to_have_count(1)
        expect(table).not_to_contain_text("yardstick")
    assert len(meta["models"]) == 3
    expect(page.get_by_role("heading", name="The 3 methods compared")).to_be_visible()
    forecasting = [model["label"] for model in meta["models"] if not model["is_yardstick"]]
    expect(page.get_by_text(f"{yardstick['label']} uses the same month's value from the previous year. We use it as "
                            f"a simple reference to check whether {' and '.join(forecasting)} make better "
                            "predictions.")).to_be_visible()
    expect(page.get_by_text("RMSE and MAE measure prediction errors by comparing predicted values with actual values. "
                            "Lower values mean better predictions. RMSE gives more weight to large errors, and ● "
                            "marks the lowest error.")).to_be_visible()


def test_the_baseline_is_named_in_full_in_the_legend_and_at_its_first_mention_only(open_page, site):
    yardstick = next(model for model in api(site, "/api/meta")["models"] if model["is_yardstick"])
    assert (yardstick["label"], yardstick["plain_label"]) == ("Seasonal naive", "Seasonal naive (same month last year)")
    page = open_page(f"#/models?district={EXAMPLE_ID}", MODELS_TITLE)
    expect(page.locator("canvas")).to_have_count(3)
    assert yardstick["plain_label"] in every_text_shown(page)
    text = page.locator("main").inner_text()
    assert text[text.index(yardstick["label"]):].startswith(yardstick["plain_label"])
    sentences = text[text.index(f"{yardstick['label']} uses the same month's value"):]
    assert yardstick["label"] in sentences[len(yardstick["label"]):]
    assert yardstick["plain_label"] not in sentences


def test_the_short_summary_lines_carry_the_api_numbers(open_page, site):
    meta = api(site, "/api/meta")
    comparison = api(site, "/api/model-accuracy")
    choosing, reporting = comparison["groups"]
    shown = next(model for model in meta["models"] if model["is_model_shown"])
    rival = next(model for model in meta["models"] if not model["is_model_shown"] and not model["is_yardstick"])
    yardstick = next(model for model in meta["models"] if model["is_yardstick"])
    years_ahead = [row for row in comparison["by_horizon_year"] if row["model"] == shown["model"]]
    coverage = [row["coverage_pct"] for row in years_ahead]
    lowest_in_both = all(score(group, shown)["score_mm"] == min(row["score_mm"] for row in group["models"])
                         for group in (choosing, reporting))

    def against(group):
        mine, theirs = score(group, shown)["score_mm"], score(group, rival)["score_mm"]
        return f"{math.floor(abs(theirs - mine) / theirs * 100 + 0.5)}% {'lower' if mine < theirs else 'higher'}"

    def years(group):
        return f"{group['cutoffs'][0][:4]}–{group['cutoffs'][-1][:4]}"

    page = open_page("#/models", MODELS_TITLE)
    summary = page.get_by_role("region", name="Summary")
    expect(summary).to_contain_text(
        f"{shown['label']}'s prediction error was {against(choosing)} than {rival['label']}'s in the first test period "
        f"and {against(reporting)} in the second.")
    expect(summary).to_contain_text(
        f"in all {reporting['districts']} districts from {len(choosing['cutoffs']) + len(reporting['cutoffs'])} "
        "test dates")
    expect(summary).to_contain_text(
        f"{shown['label']} predictions are more accurate for the near future and become less certain over time. The "
        f"typical prediction error was {years_ahead[0]['median_rmse_mm']:.1f} mm in the first year and "
        f"{years_ahead[1]['median_rmse_mm']:.1f} mm in the second year. {shown['label']}'s "
        f"{round(meta['interval_width'] * 100)}% prediction range included the actual groundwater values in "
        f"{min(coverage):.0f}% to {max(coverage):.0f}% of cases, depending on the year ahead.")
    expect(page.get_by_text(f"Two test periods: {years(choosing)} to set up the models, and {years(reporting)} to "
                            "measure their accuracy.")).to_be_visible()
    callout = page.locator(".callout")
    expect(callout).to_contain_text(
        f"{shown['label']} achieved the lowest prediction error in {score(reporting, shown)['district_wins']} out of "
        f"{reporting['districts']} districts in the second test period.")
    overall = f"It performed better overall than {rival['label']} and the {yardstick['label']} baseline."
    if lowest_in_both:
        expect(callout).to_contain_text(overall)
    else:
        expect(callout).not_to_contain_text(overall)
    expect(page.get_by_text("Details for experts")).to_have_count(0)
    expect(page.locator(".timeline")).to_have_count(0)


@pytest.mark.parametrize("viewport", [LAPTOP, PHONE], ids=["laptop", "phone"])
def test_the_reliable_horizon_card_gives_the_rules_and_the_result_of_the_api_in_plain_words(open_page, site, viewport):
    meta = api(site, "/api/meta")
    horizon = api(site, "/api/model-accuracy")["reliable_horizon"]
    months = horizon["horizon_months"]
    page = open_page("#/models", MODELS_TITLE, viewport=viewport)
    card = page.get_by_role("region", name="Reliable horizon")
    expect(card.get_by_role("heading")).to_have_text("How far ahead the forecast is reliable")
    expect(card.locator(".headline-text")).to_have_text(f"H = {months} months")
    expect(card.locator(".fact-label")).to_have_text(["Rule a · lower error", "Rule b · 80% range"])
    expect(card.locator(".fact-value")).to_have_text([f"At least {horizon['min_districts']} of 35 districts",
                                                      f"At least {horizon['min_coverage_pct']}% of the time"])
    expect(card.locator(".fact-sub")).to_have_text([
        f"ARIMA must have a lower prediction error than the Seasonal naive model in at least "
        f"{horizon['min_districts']} districts.",
        f"The actual groundwater value must fall within ARIMA's {round(meta['interval_width'] * 100)}% prediction "
        f"range at least {horizon['min_coverage_pct']}% of the time."])
    after = (" After that, its performance does not consistently meet the required conditions."
             if months < meta["horizon_months"] else "")
    expect(card.locator(".plain-line")).to_have_text(
        f"Our testing shows that ARIMA meets both reliability conditions for the first {months} months.{after}")
    expect(card.locator(".note")).to_have_text(
        "Forecast reliability was checked using historical data from different testing periods. "
        f"The {months}-month limit represents the period during which both reliability conditions were satisfied.")
    expect(card).not_to_contain_text(horizon["reason"])
    if viewport == LAPTOP:
        first, second = (rule.bounding_box() for rule in card.locator(".fact").all())
        assert first["y"] == second["y"] and first["x"] < second["x"]
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.page_errors == []


def test_the_forecast_of_the_model_shown_is_drawn_with_one_short_note(open_page, site):
    meta = api(site, "/api/meta")
    shown = next(model for model in meta["models"] if model["is_model_shown"])
    page = open_page(f"#/models?district={EXAMPLE_ID}", MODELS_TITLE)
    expect(page.get_by_role("heading", name=f"{shown['label']}'s forecast for the next "
                                            f"{meta['horizon_months'] // 12} years")).to_be_visible()
    expect(page.get_by_role("img", name=re.compile(r"monthly groundwater storage in mm, real from"))).to_be_visible()
    expect(page.locator(".chart-note")).to_have_text(
        f"The chart shows {shown['label']}'s groundwater forecast for the selected district. The shaded area represents "
        f"the {round(meta['interval_width'] * 100)}% prediction range, showing the uncertainty in future estimates.")
    expect(page.get_by_text(meta["notes"]["forecast"])).to_have_count(0)
    assert page.page_errors == []


def test_the_forecast_chart_has_a_dashed_line_where_the_reliable_horizon_ends(open_page, site):
    months = api(site, "/api/model-accuracy")["reliable_horizon"]["horizon_months"]
    context = int(re.search(r"FORECAST_CONTEXT_MONTHS = (\d+)", SETTINGS).group(1))
    forecast = api(site, f"/api/districts/{EXAMPLE_ID}/forecast")["months"]
    labels = api(site, f"/api/districts/{EXAMPLE_ID}/monthly")["months"][-context:] + forecast
    page = open_page(f"#/models?district={EXAMPLE_ID}", MODELS_TITLE)
    chart = page.get_by_role("img", name=re.compile(f"A dashed line marks H = {months} months, where the reliable "
                                                    "horizon ends"))
    expect(chart).to_be_visible()
    page.evaluate(RECORD_CHART_PLACES)
    page.set_viewport_size({"width": LAPTOP["width"] - 40, "height": LAPTOP["height"]})
    page.wait_for_timeout(500)
    drawn = [item for item in page.evaluate("window.chartPlaces") if item["chart"] == chart.get_attribute("aria-label")]
    ticks = {item["text"]: item["x"] for item in drawn if re.fullmatch(r"\d{4}", item["text"])}
    first, last = min(ticks), max(ticks)
    step = (ticks[last] - ticks[first]) / (labels.index(f"{last}-01") - labels.index(f"{first}-01"))
    line = ticks[first] + (len(labels) - len(forecast) + months - 0.5 - labels.index(f"{first}-01")) * step
    label = [item for item in drawn if item["text"] == f"H = {months} months"][-1]
    beside = label["x"] - 4 if label["x"] > line else label["x"] + label["width"] + 4
    assert beside == pytest.approx(line, abs=1.5)
    assert page.page_errors == []


def test_the_district_list_is_in_the_forecast_card_and_changes_its_district(open_page, site):
    other = next(district for district in api(site, "/api/districts") if district["district_id"] != EXAMPLE_ID)
    page = open_page(f"#/models?district={EXAMPLE_ID}", MODELS_TITLE)
    card = page.locator("section.card", has=page.get_by_role("heading", name=re.compile("forecast for the next")))
    expect(page.locator("select")).to_have_count(1)
    card.locator("select").select_option(str(other["district_id"]))
    expect(card.get_by_role("heading")).to_contain_text(other["name"])
    expect(page.get_by_text("Past forecasts against what really happened")).to_have_count(0)
    assert page.page_errors == []


def test_the_about_page_lists_the_sources_with_their_links_and_no_limitations(open_page, site):
    meta = api(site, "/api/meta")
    page = open_page("#/about", ABOUT_TITLE)
    expect(page.get_by_role("heading", name=f"The {len(meta['sources'])} data sources")).to_be_visible()
    sources = page.locator(".sources li")
    expect(sources).to_have_count(len(meta["sources"]))
    for item, source in zip(sources.all(), meta["sources"]):
        expect(item).to_contain_text(source["name"])
        links = PRODUCER_LINKS.get(source["name"]) or [(link["label"], link["url"]) for link in source["links"]]
        expect(item.get_by_role("link")).to_have_text([label for label, url in links])
        for link, (label, url) in zip(item.get_by_role("link").all(), links):
            expect(link).to_have_attribute("href", url)
    expect(page.get_by_role("link", name="Earth Engine catalogue")).to_have_count(0)
    tubewells = sources.filter(has_text="Table 8.11")
    expect(tubewells).to_contain_text("the share of them individually owned (Table 8.12)")
    expect(tubewells.locator(".note").first).to_have_text(
        "Table 8.11 lists tubewells and lift pumps together; only the tubewells are counted.")
    expect(page.locator(".pipeline li")).to_have_count(4)
    expect(page.get_by_role("heading", name="Limitations")).to_have_count(0)
    expect(page.locator(".footer")).to_have_text(FOOTER)


def test_each_chart_names_only_its_own_source(open_page):
    page = open_page(f"#/dataset?district={EXAMPLE_ID}", DATASET_TITLE)
    expect(page.locator(".explorer-charts .chart-source")).to_have_text([GROUNDWATER_SOURCE, "Source: CHIRPS."])
    expect(page.locator(".footer")).to_have_text(FOOTER)
    page = open_page(f"#/models?district={EXAMPLE_ID}", MODELS_TITLE)
    forecast = page.locator("figure", has=page.locator("canvas[aria-label*='then the forecast']"))
    expect(forecast.locator(".chart-source")).to_have_text(GROUNDWATER_SOURCE)
    expect(page.locator(".chart-source", has_text="CHIRPS")).to_have_count(0)

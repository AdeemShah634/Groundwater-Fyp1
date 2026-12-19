import json
import re

from fastapi.testclient import TestClient

from api import schemas
from api.main import create_app
from core import config

WEB_SOURCE = config.PROJECT_ROOT / "web" / "src"
FYP1_ADDRESSES = {"/api/meta", "/api/districts", "/api/boundaries", "/api/model-accuracy",
                  "/api/districts/{district_id}/monthly", "/api/districts/{district_id}/forecast",
                  "/api/dataset", "/api/download/monthly.csv", "/api/download/demand.csv"}
FYP2_WORDS = re.compile(r"stress|risk|ranking|outlook", re.IGNORECASE)


def test_the_api_offers_the_four_pages_addresses_and_no_other():
    app = create_app("postgresql+psycopg://nobody:nothing@127.0.0.1:1/nothing", warm_cache=False)
    assert set(app.openapi()["paths"]) == FYP1_ADDRESSES
    with TestClient(app) as client:
        for address in ("/api/stress", "/api/risk", "/api/trends"):
            assert client.get(address).status_code == 404, address


def test_no_answer_or_note_carries_stress_levels_risk_scores_or_an_outlook():
    for model in (schemas.Meta, schemas.MonthlySeries, schemas.ForecastSeries, schemas.ModelComparison):
        assert not [name for name in model.model_fields if FYP2_WORDS.search(name) or name == "percentile"], model
    assert not [key for key, note in config.USER_NOTES.items() if FYP2_WORDS.search(f"{key} {note}")]


def test_the_website_has_the_four_pages_only():
    routes = (WEB_SOURCE / "route.js").read_text(encoding="utf-8")
    assert 'const PAGES = ["overview", "dataset", "models", "about"];' in routes
    assert sorted(path.name for path in (WEB_SOURCE / "pages").iterdir()) == [
        "AboutPage.jsx", "DatasetPage.jsx", "ModelsPage.jsx", "OverviewPage.jsx"]
    components = {path.stem for path in (WEB_SOURCE / "components").iterdir()}
    assert not components & {"MapView", "MonthSlider", "Legend", "Patterns", "DistrictPanel", "SummaryCards"}


def test_the_website_has_no_interactive_map_library():
    package = json.loads((config.PROJECT_ROOT / "web" / "package.json").read_text(encoding="utf-8"))
    assert set(package["dependencies"]) == {"chart.js", "react", "react-chartjs-2", "react-dom"}
    for path in WEB_SOURCE.rglob("*.js*"):
        assert "leaflet" not in path.read_text(encoding="utf-8").lower(), path.name


def test_no_code_or_report_names_a_rules_file_that_is_not_in_the_repository():
    folders = [config.PROJECT_ROOT / folder for folder in ("api", "core", "scripts", "web/src", "docs/reports")]
    paths = [config.PROJECT_ROOT / "README.md", *(path for folder in folders for path in folder.rglob("*")
                                                   if path.suffix in {".py", ".js", ".jsx", ".md"})]
    assert len(paths) > 20
    assert not [path.name for path in paths if "CLAUDE.md" in path.read_text(encoding="utf-8")]


def test_the_long_term_outlook_is_not_here():
    assert not (config.PROJECT_ROOT / "core" / "outlook.py").exists()
    assert not [name for name in vars(config) if "OUTLOOK" in name or name.startswith("MAP_FORECAST")]

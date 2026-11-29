import os
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "docs" / "reports"
FIGURES_DIR = PROJECT_ROOT / "docs" / "figures"


def newest_saved_update(updates_dir):
    if not Path(updates_dir).is_dir():
        return None
    saved = sorted(path for path in Path(updates_dir).iterdir()
                   if path.is_dir() and re.fullmatch(r"\d{4}-\d{2}", path.name))
    return saved[-1] if saved else None


SATELLITE_UPDATES_DIR = RAW_DIR / "satellite_updates"
SATELLITE_DIR = newest_saved_update(SATELLITE_UPDATES_DIR) or RAW_DIR

GROUNDWATER_CSV = SATELLITE_DIR / "balochistan_groundwater_monthly.csv"
RAINFALL_CSV = SATELLITE_DIR / "balochistan_rainfall_monthly.csv"
DISTRICTS_GEOJSON = SATELLITE_DIR / "balochistan_districts.geojson"
POPULATION_CSV = RAW_DIR / "balochistan_population_census_2023.csv"
TUBEWELLS_CSV = RAW_DIR / "balochistan_tubewells_agri_census_2024.csv"
OWNERSHIP_CSV = RAW_DIR / "balochistan_tubewell_ownership_agri_census_2024.csv"
CHECKSUMS_FILE = RAW_DIR / "CHECKSUMS.txt"
COMBINED_CSV = PROCESSED_DIR / "combined_monthly.csv"
DEMAND_CSV = PROCESSED_DIR / "demand_by_district.csv"
FORECAST_CSV = PROCESSED_DIR / "forecasts.csv"
BACKTEST_CSV = PROCESSED_DIR / "backtest_results.csv"
ACCURACY_CSV = PROCESSED_DIR / "model_accuracy.csv"
FORECAST_RUN_FILE = PROCESSED_DIR / "forecast_run.json"
DATA_QUALITY_REPORT = REPORTS_DIR / "part-01-data-quality.md"
TREND_REPORT = REPORTS_DIR / "part-04-trends.md"
ACCURACY_REPORT = REPORTS_DIR / "part-05-accuracy.md"
STRESS_REPORT = REPORTS_DIR / "part-06-stress-levels.md"
RISK_REPORT = REPORTS_DIR / "part-06-risk-index.md"
UPDATE_REPORT = REPORTS_DIR / "part-07-satellite-update.md"
RELIABLE_HORIZON_REPORT = REPORTS_DIR / "reliable-horizon.md"

DISTRICT_NAMES = (
    "Awaran", "Barkhan", "Chagai", "Chaman", "Dera Bugti", "Duki", "Gwadar", "Harnai", "Jaffarabad",
    "Jhal Magsi", "Kachhi", "Kalat", "Kech", "Kharan", "Khuzdar", "Killa Abdullah", "Killa Saifullah",
    "Kohlu", "Lasbela", "Lehri", "Loralai", "Mastung", "Musakhel", "Nasirabad", "Nushki", "Panjgur",
    "Pishin", "Quetta", "Shaheed Sikandarabad", "Sherani", "Sibi", "Sohbatpur", "Washuk", "Zhob", "Ziarat",
)

FIRST_MONTH = "2003-02"
V2_LAST_MONTH = "2026-05"
LAST_MONTH = SATELLITE_DIR.name if SATELLITE_DIR != RAW_DIR else V2_LAST_MONTH

EXPECTED_GWS_RANGE_MM = (344.7, 617.3)
EXPECTED_RAIN_RANGE_MM = (0.4, 286.1)

GRACE_GAP_FIRST_MONTH = "2017-07"
GRACE_GAP_LAST_MONTH = "2018-05"

MIN_DAILY_IMAGES_PER_MONTH = 25
PENTADS_PER_MONTH = 6

FLAG_OK = "ok"
FLAG_MISSING = "missing"
FLAG_INVALID = "invalid"
FLAG_INCOMPLETE = "incomplete"
FLAG_UNVERIFIED = "unverified_completeness"
UNUSABLE_FLAGS = (FLAG_MISSING, FLAG_INVALID, FLAG_INCOMPLETE)

MIN_LONGITUDE = 60.0
MAX_LONGITUDE = 71.0
MIN_LATITUDE = 24.0
MAX_LATITUDE = 33.0

PBS_DISTRICT_COUNT = 34
PBS_POPULATION_TOTAL = 14_894_402
PBS_TUBEWELLS_TOTAL_ABOUT = 147_477
PBS_TUBEWELLS_TOLERANCE = 5
PBS_DISTRICT_WITHOUT_TUBEWELLS = "Sohbatpur"

LARGEST_JUMPS_TO_REPORT = 5

MONTHS_PER_YEAR = 12
SIGNIFICANCE_LEVEL = 0.05
WETTEST_MONTHS = 3

VARIABLE_GROUNDWATER = "groundwater"
VARIABLE_RAINFALL_ANNUAL = "rainfall_annual"
VARIABLE_RAINFALL_MONTHLY = "rainfall_monthly"

TEST_TUBEWELLS = "groundwater_slope_vs_tubewells_per_100_km2"
TEST_POPULATION = "groundwater_slope_vs_population_per_km2"
TEST_RAINFALL_ANNUAL = "groundwater_slope_vs_rainfall_annual_slope"
TEST_RAINFALL_MONTHLY = "groundwater_slope_vs_rainfall_monthly_slope"
TEST_SLOPE_LATITUDE = "groundwater_slope_vs_latitude"
TEST_TUBEWELLS_LATITUDE = "tubewells_per_100_km2_vs_latitude"
TEST_TUBEWELLS_HOLDING_LATITUDE = "groundwater_slope_vs_tubewells_holding_latitude_fixed"

BOUNDARY_MISMATCH_DISTRICTS = ("Kalat", "Kharan", "Killa Abdullah", "Killa Saifullah", "Mastung",
                               "Shaheed Sikandarabad", "Sherani", "Zhob")

MODERATE_CORRELATION = 0.3
STRONG_CORRELATION = 0.5

GRACE_MEANINGFUL_AREA_KM2 = 200_000
LARGEST_DISTRICT_AREA_KM2 = 44_468

OVER_EXTRACTION_SENTENCE = ("Districts with more tubewells are losing groundwater faster while rainfall shows no "
                            "matching pattern — consistent with over-extraction.")

FORECAST_HORIZON_MONTHS = 60
FORECAST_INTERVAL_WIDTH = 0.80

MODEL_PROPHET = "prophet"
MODEL_ARIMA = "arima"
MODEL_SEASONAL_NAIVE = "seasonal_naive"
MODEL_AVERAGE_YEAR = "average_year"
FORECAST_MODELS = (MODEL_PROPHET, MODEL_ARIMA, MODEL_SEASONAL_NAIVE, MODEL_AVERAGE_YEAR)
FORECASTING_MODELS = (MODEL_ARIMA, MODEL_PROPHET)
MODEL_LABELS = {MODEL_PROPHET: "Prophet", MODEL_ARIMA: "ARIMA", MODEL_SEASONAL_NAIVE: "Seasonal-naive",
                MODEL_AVERAGE_YEAR: "Normal year"}
MODEL_PLAIN_LABELS = {**MODEL_LABELS, MODEL_SEASONAL_NAIVE: "Same as last year (simple guess)",
                      MODEL_AVERAGE_YEAR: "Normal year (simple guess)"}
MODEL_SHOWN = MODEL_ARIMA
MODEL_SHOWN_CHOICE = ("chosen by the Part 5 rule: of ARIMA and Prophet, the lower score on the choosing cut-offs, "
                      "confirmed on the reporting cut-offs; both scores were already known when the rule was applied")
MODEL_SHOWN_HISTORY = ("The original plan named Prophet as the main model; Part 5 chose ARIMA after the results on the "
                       "reporting cut-offs had been seen. Later reviews tested five more models, and for a time the "
                       "average of two of them was shown: its error was a little lower than ARIMA's on both groups of "
                       "cut-offs. The project was then simplified to ARIMA and Prophet, so that every model shown can "
                       "be explained and checked, and the same rule chose ARIMA again (the other models are recorded "
                       "in docs/reports/forecast-review.md). The accuracy reported above is that of the winner of "
                       "these comparisons, which flatters it a little.")
MODELS_WITH_BAND = tuple(model for model in FORECAST_MODELS if model != MODEL_SEASONAL_NAIVE)
BAND_COVERAGE_SLACK_POINTS = 5

TUNING_ORIGINS = ("2009-05", "2010-05", "2011-05", "2012-05")
REPORTING_ORIGINS = ("2017-05", "2018-05", "2019-05", "2020-05", "2021-05")

PROPHET_CHANGEPOINT_PRIOR_SCALES = (0.001, 0.01, 0.05, 0.5)
ARIMA_CANDIDATES = (
    ((0, 1, 1), (0, 1, 1, MONTHS_PER_YEAR), "n"),
    ((1, 0, 0), (0, 1, 1, MONTHS_PER_YEAR), "n"),
    ((1, 1, 1), (1, 0, 0, MONTHS_PER_YEAR), "n"),
    ((1, 0, 0), (1, 0, 0, MONTHS_PER_YEAR), "c"),
)

ARIMA_MAX_ITERATIONS = 200

FORECAST_RANDOM_SEED = 2026
FORECAST_WORKERS = 3

FLOOR_MARGIN_MM = 0.5
EXAMPLE_DISTRICT = "Quetta"

RELIABLE_BLOCK_MONTHS = 3
RELIABLE_YARDSTICKS = (MODEL_SEASONAL_NAIVE, MODEL_AVERAGE_YEAR)
RELIABLE_MIN_DISTRICTS = 18
RELIABLE_MIN_COVERAGE_PCT = 70
FLOOD_FIRST_MONTH = "2022-07"
RELIABLE_HORIZON_MONTHS = 0

STRESS_PERCENTILE_KIND = "mean"
STRESS_SEVERE = "Severe"
STRESS_CRITICAL = "Critical"
STRESS_MODERATE = "Moderate"
STRESS_STABLE = "Stable"
STRESS_LEVELS = (STRESS_SEVERE, STRESS_CRITICAL, STRESS_MODERATE, STRESS_STABLE)
STRESS_SEVERE_BELOW = 10
STRESS_CRITICAL_BELOW = 20
STRESS_MODERATE_UP_TO = 30
STRESS_COLOURS = {STRESS_SEVERE: "#8B4513", STRESS_CRITICAL: "#D7301F", STRESS_MODERATE: "#FEC44F",
                  STRESS_STABLE: "#31A354"}

RISK_DEPLETION = "depletion_score"
RISK_RAINFALL_DEFICIT = "rainfall_deficit_score"
RISK_EXTRACTION = "extraction_score"
RISK_COMPONENTS = (RISK_DEPLETION, RISK_RAINFALL_DEFICIT, RISK_EXTRACTION)
RISK_COMPONENT_LABELS = {RISK_DEPLETION: "Depletion rate", RISK_RAINFALL_DEFICIT: "Rainfall deficit",
                         RISK_EXTRACTION: "Extraction pressure"}
RISK_WEIGHTS = {RISK_DEPLETION: 1, RISK_RAINFALL_DEFICIT: 1, RISK_EXTRACTION: 1}
RISK_SCORE_DECIMALS = 9
SENSITIVITY_WEIGHT = 2
RISK_TOP_DISTRICTS = 10

SOURCE_LINE = "Source: NASA GLDAS-2.2 GRACE-DA, CHIRPS, PBS"
DISTRICT_AVERAGE_NOTE = "Each district is an average over the whole district, not a single-well measurement."
CHART_SIZE_INCHES = (8, 5)
CHART_DPI = 150
CHART_SURFACE = "#fcfcfb"
CHART_TEXT = "#0b0b0b"
CHART_TEXT_SECONDARY = "#52514e"
CHART_GRID = "#e1e0d9"
CHART_AXIS = "#c3c2b7"
CHART_POINT_SIZE = 42
CHART_POINT = "#2a78d6"
CHART_POINT_FLAGGED = "#eb6834"
MODEL_COLOURS = {MODEL_PROPHET: CHART_POINT, MODEL_ARIMA: CHART_POINT_FLAGGED, MODEL_SEASONAL_NAIVE: "#1baf7a",
                 MODEL_AVERAGE_YEAR: "#eda100"}
MODEL_MARKERS = {MODEL_PROPHET: "o", MODEL_ARIMA: "s", MODEL_SEASONAL_NAIVE: "^", MODEL_AVERAGE_YEAR: "X"}
CHART_BAND_OPACITY = 0.22
CHART_LABEL_GAP = 0.055
CHART_MAX_LINE_NAMES = 4
FASTEST_FALLING_TO_LABEL = 5
HIGHEST_VALUES_TO_LABEL = 2
CHART_NAME_POSITIONS = ((6, 0, "left", "center"), (-6, 0, "right", "center"),
                        (0, 7, "center", "bottom"), (0, -7, "center", "top"))
CHART_POINT_CLEARANCE_PIXELS = 4
MAP_SIZE_INCHES = (9, 7)
MAP_GRID_SIZE_INCHES = (12, 9)
RANKING_CHART_SIZE_INCHES = (8, 10.5)
MAP_MARGIN_DEGREES = 0.3
STRESS_HATCHES = {STRESS_SEVERE: "xxx", STRESS_CRITICAL: "///", STRESS_MODERATE: None, STRESS_STABLE: None}
FLOOR_MARKER = "v"
RISK_MAP_RAMP = ("#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b")
RISK_COMPONENT_COLOURS = dict(zip(RISK_COMPONENTS, MODEL_COLOURS.values()))

ENV_FILE = PROJECT_ROOT / ".env"


def env_setting(name, env_file=ENV_FILE):
    if os.environ.get(name):
        return os.environ[name]
    if Path(env_file).exists():
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip() or None
    return None


MAINTENANCE_DATABASE = "postgres"
DATABASE_CONNECT_TIMEOUT_SECONDS = 5
DATABASE_HELP = "Open Docker Desktop, wait for 'Engine running', then run: docker compose up -d --wait"
TEST_DATABASE_NAME = "groundwater_test"
MAP_SRID = 4326
SQUARE_METRES_PER_KM2 = 1_000_000

MAP_TOTAL_AREA_KM2 = 346_510
MAP_AREA_TOLERANCE_PERCENT = 0.5
SIMPLIFY_TOLERANCE_DEGREES = 0.001
MAX_SIMPLIFIED_AREA_CHANGE_PERCENT = 0.5
GEOJSON_DECIMALS = 4
MAX_BOUNDARIES_KB = 300

RUN_SUCCESS = "success"
RUN_FAILED = "failed"

EE_PROJECT_SETTING = "EE_PROJECT"
EE_GROUNDWATER_COLLECTION = "NASA/GLDAS/V022/CLSM/G025/DA1D"
EE_GROUNDWATER_BAND = "GWS_tavg"
EE_RAINFALL_COLLECTION = "UCSB-CHG/CHIRPS/PENTAD"
EE_RAINFALL_BAND = "precipitation"
EE_DISTRICTS_COLLECTION = "projects/sat-io/open-datasets/FAO/GAUL/GAUL_2024_L2"
EE_COUNTRY = "Pakistan"
EE_PROVINCE_NAMES = ("Balochistan", "Baluchistan")
EE_DISSOLVE_ERROR_MARGIN_M = 10
EE_GROUNDWATER_SCALE_M = 27830
EE_RAINFALL_SCALE_M = 5566
EE_TILE_SCALE = 4
EE_MONTHS_PER_REQUEST = 12
EE_REQUEST_WORKERS = 3
LAST_PENTAD_START_DAY = 26
UPDATE_DIFFERENCE_MM = 0.01
UPDATE_RECORD_NAME = "extraction.json"

PROJECT_TITLE = "Groundwater Sustainability Monitoring & Forecasting System for Balochistan"
API_PREFIX = "/api"
API_VERSION = "1.0"
API_GZIP_MINIMUM_BYTES = 1000
API_RESPONSE_TARGET_MS = 300

API_PORT = 8001
WEB_PORT = 4174
DEMO_START_TIMEOUT_SECONDS = 60
DATA_FILES_LABEL = ("the verified v2 extraction" if SATELLITE_DIR == RAW_DIR
                    else f"the satellite update saved for {SATELLITE_DIR.name}")
USER_NOTES = {
    "stored_water": "Groundwater is the amount of water stored underground, in millimetres of water. It is not the "
                    "depth to the water table.",
    "district_average": DISTRICT_AVERAGE_NOTE + " The groundwater data come in satellite cells about 28 km across.",
    "floor": f"On the floor: within {FLOOR_MARGIN_MM} mm of the district's lowest real value, or under it.",
    "forecast": f"Forecast months show the forecast of the model shown ({MODEL_LABELS[MODEL_SHOWN]}). Its line is "
                "the most likely path: "
                "about what a typical year would bring. Real years vary a lot, and no forecast can know a flood or a "
                f"drought in advance. The shaded band is the {FORECAST_INTERVAL_WIDTH:.0%} range: the real value "
                f"should fall inside it about {FORECAST_INTERVAL_WIDTH * 10:.0f} times in 10. Uncertainty grows with "
                "time, so later years are only rough guides.",
    "models": f"{len(FORECAST_MODELS)} methods were tested in the same way. "
              f"{' and '.join(MODEL_LABELS[model] for model in FORECASTING_MODELS)} are the forecasting models. The "
              "other two are yardsticks, simple forecasts a model must beat: seasonal-naive repeats the same month of "
              "the year before, and the normal year repeats each calendar month's past average.",
    "trend": "Read the rising and falling labels with care: the plain trend test used for them is overconfident, "
             "because neighbouring months are nearly the same measurement. A corrected test finds about half as "
             "many significant falls.",
    "boundary_mismatch": "This district's map border and its census (PBS) border differ by more than 20% in area, so "
                         "its per-km² figures are approximate.",
    "grace_gap": f"{GRACE_GAP_FIRST_MONTH} to {GRACE_GAP_LAST_MONTH}: between the GRACE and GRACE-FO satellite "
                 "missions, when the values come from NASA's model alone.",
    "coverage": f"The map has {len(DISTRICT_NAMES)} districts. Balochistan has 42, but the 7 newest have no public "
                "boundaries yet (FAO GAUL 2024).",
    "consistent_with": "Patterns are described as consistent with over-extraction: these data show where and how fast "
                       "stored water falls, not why.",
    "snapshots": "Population (2023 census) and tubewells (2024 agricultural census) are single snapshots, used as "
                 "fixed figures, not as yearly series.",
}

DATASETS = ("Groundwater storage", "Rainfall", "Demand: population and tubewells")
DATA_SOURCES = (
    {"name": "NASA GLDAS-2.2 CLSM GRACE-DA", "gives": "Groundwater storage, mm of stored water: daily images averaged "
     "per month and over each district", "via": f"Google Earth Engine, {EE_GROUNDWATER_COLLECTION}, band "
     f"{EE_GROUNDWATER_BAND}", "links": [{"label": "Earth Engine catalogue", "url": "https://developers.google.com/"
                                          "earth-engine/datasets/catalog/NASA_GLDAS_V022_CLSM_G025_DA1D"}]},
    {"name": "CHIRPS", "gives": "Rainfall: 5-day totals summed to monthly totals (mm) and averaged over each district",
     "via": f"Google Earth Engine, {EE_RAINFALL_COLLECTION}", "links": [{"label": "Earth Engine catalogue", "url":
                                                                       "https://developers.google.com/earth-engine/"
                                                                       "datasets/catalog/UCSB-CHG_CHIRPS_PENTAD"}]},
    {"name": "PBS 7th Population & Housing Census 2023, Table 1", "gives": "Population of each district in 2023",
     "via": "Pakistan Bureau of Statistics", "links": [{"label": "Table 1 (PDF)", "url": "https://www.pbs.gov.pk/"
                                                        "wp-content/uploads/census_tables/tables/"
                                                        "table_1_balochistan_districts.pdf"}]},
    {"name": "PBS Agricultural Census 2024, Balochistan Tables 8.11 and 8.12", "gives": "Tubewells of each district in "
     "2024 (Table 8.11), and the share individually owned (Table 8.12: the same tubewells, never added)",
     "via": "Pakistan Bureau of Statistics",
     "links": [{"label": "Table 8.11 (Excel)", "url": "https://www.pbs.gov.pk/wp-content/uploads/2020/07/Table-8.11.xlsx"},
               {"label": "Table 8.12 (Excel)", "url": "https://www.pbs.gov.pk/wp-content/uploads/2020/07/Table-8.12.xlsx"}]},
    {"name": "FAO GAUL 2024, level 2", "gives": f"District boundaries: the {len(DISTRICT_NAMES)} districts of the map",
     "via": f"Google Earth Engine community catalogue, {EE_DISTRICTS_COLLECTION}",
     "links": [{"label": "Catalogue page", "url": "https://gee-community-catalog.org/projects/gaul/"}]},
)
DEMAND_NOTES = {
    "shared": "PBS counts {districts} as one district, so both show the combined PBS figures, spread over their "
              "combined map area.",
    "estimated": "PBS has no tubewell count for this district: the number is estimated from Jaffarabad's tubewells per "
                 "km² and flagged.",
    "no_ownership": "PBS gives no ownership figure for this district: shown as –, never as zero.",
}
DISTRICT_DATA_NOTES = {
    "Lasbela": "Hub is not a separate district on the map or in the PBS figures: it is counted inside Lasbela.",
    "Shaheed Sikandarabad": "PBS calls this district Surab.",
}
DOWNLOAD_NAMES = {"monthly": "balochistan_groundwater_rainfall_monthly.csv",
                  "demand": "balochistan_demand_by_district.csv"}

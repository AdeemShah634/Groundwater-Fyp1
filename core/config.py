# All the settings in one place: files, dates, model settings, limits and labels.

import os
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def newest_saved_update(updates_dir):
    return max(path for path in Path(updates_dir).iterdir()
               if path.is_dir() and re.fullmatch(r"\d{4}-\d{2}", path.name))


SATELLITE_UPDATES_DIR = RAW_DIR / "satellite_updates"
SATELLITE_DIR = newest_saved_update(SATELLITE_UPDATES_DIR)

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

DISTRICT_NAMES = (
    "Awaran", "Barkhan", "Chagai", "Chaman", "Dera Bugti", "Duki", "Gwadar", "Harnai", "Jaffarabad",
    "Jhal Magsi", "Kachhi", "Kalat", "Kech", "Kharan", "Khuzdar", "Killa Abdullah", "Killa Saifullah",
    "Kohlu", "Lasbela", "Lehri", "Loralai", "Mastung", "Musakhel", "Nasirabad", "Nushki", "Panjgur",
    "Pishin", "Quetta", "Shaheed Sikandarabad", "Sherani", "Sibi", "Sohbatpur", "Washuk", "Zhob", "Ziarat",
)

FIRST_MONTH = "2003-02"
LAST_MONTH = SATELLITE_DIR.name

# No GRACE satellite was measuring in these months, so the values come from the model only.
GRACE_GAP_FIRST_MONTH = "2017-07"
GRACE_GAP_LAST_MONTH = "2018-05"

# A month is complete with at least 25 daily groundwater images and all six 5-day rainfall totals.
MIN_DAILY_IMAGES_PER_MONTH = 25
PENTADS_PER_MONTH = 6

FLAG_OK = "ok"
FLAG_MISSING = "missing"
FLAG_INVALID = "invalid"
FLAG_INCOMPLETE = "incomplete"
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

MONTHS_PER_YEAR = 12
SIGNIFICANCE_LEVEL = 0.05

VARIABLE_GROUNDWATER = "groundwater"
VARIABLE_RAINFALL_ANNUAL = "rainfall_annual"

FORECAST_HORIZON_MONTHS = 60
FORECAST_INTERVAL_WIDTH = 0.80

MODEL_PROPHET = "prophet"
MODEL_ARIMA = "arima"
MODEL_SEASONAL_NAIVE = "seasonal_naive"
FORECAST_MODELS = (MODEL_PROPHET, MODEL_ARIMA, MODEL_SEASONAL_NAIVE)
FORECASTING_MODELS = (MODEL_ARIMA, MODEL_PROPHET)
MODEL_LABELS = {MODEL_PROPHET: "Prophet", MODEL_ARIMA: "ARIMA", MODEL_SEASONAL_NAIVE: "Seasonal naive"}
MODEL_PLAIN_LABELS = {**MODEL_LABELS, MODEL_SEASONAL_NAIVE: "Seasonal naive (same month last year)"}
MODEL_SHOWN = MODEL_ARIMA
MODELS_WITH_BAND = tuple(model for model in FORECAST_MODELS if model != MODEL_SEASONAL_NAIVE)

# The nine test dates. At each date a method sees only the months up to it and forecasts the next 60.
# The first four dates choose the model settings, the last five measure the accuracy.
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

# A month this close to the lowest value on record gets the small triangle on the graphs.
FLOOR_MARGIN_MM = 0.5

# The H rule, explained in core/model_choice.py.
RELIABLE_BLOCK_MONTHS = 3
RELIABLE_YARDSTICK = MODEL_SEASONAL_NAIVE
RELIABLE_MIN_DISTRICTS = 18
RELIABLE_MIN_COVERAGE_PCT = 70

MODEL_COLOURS = {MODEL_PROPHET: "#2a78d6", MODEL_ARIMA: "#eb6834", MODEL_SEASONAL_NAIVE: "#1baf7a"}
MODEL_MARKERS = {MODEL_PROPHET: "o", MODEL_ARIMA: "s", MODEL_SEASONAL_NAIVE: "^"}
CHART_BAND_OPACITY = 0.22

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
API_PORT = 8001
WEB_PORT = 4174
SERVER_START_TIMEOUT_SECONDS = 60

DATASETS = ("Groundwater storage", "Rainfall", "Demand: population and tubewells")
DEMAND_NOTES = {
    "shared": "PBS counts {districts} as one district, so both show the combined PBS figures, spread over their "
              "combined map area.",
    "estimated": "PBS has no tubewell count for this district: the number is estimated from Jaffarabad's tubewells per "
                 "km² and flagged.",
}
DISTRICT_DATA_NOTES = {
    "Lasbela": "Hub is not a separate district on the map or in the PBS figures: it is counted inside Lasbela.",
    "Shaheed Sikandarabad": "PBS calls this district Surab.",
}
DOWNLOAD_NAMES = {"monthly": "balochistan_groundwater_rainfall_monthly.csv",
                  "demand": "balochistan_demand_by_district.csv"}

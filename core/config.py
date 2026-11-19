"""Every constant in the project, defined once. Other files import from here.

Two small functions live here too, because constants depend on them: which satellite files are in use, and
reading a setting from .env.
"""

import os
import re
from pathlib import Path

# --- Paths ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "docs" / "reports"
FIGURES_DIR = PROJECT_ROOT / "docs" / "figures"


def newest_saved_update(updates_dir):
    """Take the folder of saved satellite updates; return the newest update's folder, or None if there is none.

    Each update folder is named after its newest month ('YYYY-MM'), so the newest sorts last. Other names are ignored.
    """
    if not Path(updates_dir).is_dir():
        return None
    saved = sorted(path for path in Path(updates_dir).iterdir()
                   if path.is_dir() and re.fullmatch(r"\d{4}-\d{2}", path.name))
    return saved[-1] if saved else None


# Satellite files. The verified v2 files are in data/raw/. Each update made by scripts/update_satellite_data.py is a
# complete new extraction (all three files, every month from FIRST_MONTH) saved in its own folder,
# data/raw/satellite_updates/<newest month>/, with its own CHECKSUMS.txt, and never changed afterwards.
# The project uses the newest saved update, or the v2 files while there is none (Part 7 decision).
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
FORECAST_RUN_FILE = PROCESSED_DIR / "forecast_run.json"  # When the forecasts were made, and with which settings
DATA_QUALITY_REPORT = REPORTS_DIR / "part-01-data-quality.md"
TREND_REPORT = REPORTS_DIR / "part-04-trends.md"
ACCURACY_REPORT = REPORTS_DIR / "part-05-accuracy.md"
STRESS_REPORT = REPORTS_DIR / "part-06-stress-levels.md"
RISK_REPORT = REPORTS_DIR / "part-06-risk-index.md"
UPDATE_REPORT = REPORTS_DIR / "part-07-satellite-update.md"  # The latest satellite update or check

# --- Districts: exact map spelling, alphabetical, so district_id = position + 1 ---
DISTRICT_NAMES = (
    "Awaran", "Barkhan", "Chagai", "Chaman", "Dera Bugti", "Duki", "Gwadar", "Harnai", "Jaffarabad",
    "Jhal Magsi", "Kachhi", "Kalat", "Kech", "Kharan", "Khuzdar", "Killa Abdullah", "Killa Saifullah",
    "Kohlu", "Lasbela", "Lehri", "Loralai", "Mastung", "Musakhel", "Nasirabad", "Nushki", "Panjgur",
    "Pishin", "Quetta", "Shaheed Sikandarabad", "Sherani", "Sibi", "Sohbatpur", "Washuk", "Zhob", "Ziarat",
)

# --- Satellite coverage ---
FIRST_MONTH = "2003-02"
V2_LAST_MONTH = "2026-05"  # The verified v2 files end here
LAST_MONTH = SATELLITE_DIR.name if SATELLITE_DIR != RAW_DIR else V2_LAST_MONTH  # The newest month of the files in use

# Value ranges recorded when the v2 files were verified (29 Oct 2026), shown in the report for comparison
EXPECTED_GWS_RANGE_MM = (344.7, 617.3)
EXPECTED_RAIN_RANGE_MM = (0.4, 286.1)

# Months between the GRACE and GRACE-FO missions. NASA's GLDAS-2 README does not name them;
# docs/reports/part-01-data-quality.md explains where these came from.
GRACE_GAP_FIRST_MONTH = "2017-07"
GRACE_GAP_LAST_MONTH = "2018-05"

# --- Completeness: a month with fewer inputs than this is flagged (v3 files only) ---
MIN_DAILY_IMAGES_PER_MONTH = 25
PENTADS_PER_MONTH = 6

# --- Quality flags ---
FLAG_OK = "ok"
FLAG_MISSING = "missing"
FLAG_INVALID = "invalid"
FLAG_INCOMPLETE = "incomplete"
FLAG_UNVERIFIED = "unverified_completeness"
# The later steps need whole months: a value flagged with one of these stops the pipeline (Part 7 decision), because
# a part-month of rain would look like a drought. FLAG_UNVERIFIED does not stop it: v2 files cannot prove completeness.
UNUSABLE_FLAGS = (FLAG_MISSING, FLAG_INVALID, FLAG_INCOMPLETE)

# --- Map checks: Balochistan's extent in degrees, with a margin; a coordinate outside means a wrong CRS ---
MIN_LONGITUDE = 60.0
MAX_LONGITUDE = 71.0
MIN_LATITUDE = 24.0
MAX_LATITUDE = 33.0

# --- PBS expectations ---
PBS_DISTRICT_COUNT = 34
PBS_POPULATION_TOTAL = 14_894_402
PBS_TUBEWELLS_TOTAL_ABOUT = 147_477
PBS_TUBEWELLS_TOLERANCE = 5
PBS_DISTRICT_WITHOUT_TUBEWELLS = "Sohbatpur"

# --- Report ---
LARGEST_JUMPS_TO_REPORT = 5

# --- Trends ---
MONTHS_PER_YEAR = 12
SIGNIFICANCE_LEVEL = 0.05  # A p-value below this is called significant, in the trend tests and the evidence test
WETTEST_MONTHS = 3  # Used only to show how unevenly rain falls through the year

# Values of trends.variable. Rainfall has two: whole-year totals decide evidence test 3 (Syed's decision in Part 4);
# the monthly slope uses groundwater's method and is shown beside it, because the two give different answers.
VARIABLE_GROUNDWATER = "groundwater"
VARIABLE_RAINFALL_ANNUAL = "rainfall_annual"
VARIABLE_RAINFALL_MONTHLY = "rainfall_monthly"

# --- Evidence test ---
# Values of evidence_tests.test_name
TEST_TUBEWELLS = "groundwater_slope_vs_tubewells_per_100_km2"
TEST_POPULATION = "groundwater_slope_vs_population_per_km2"
TEST_RAINFALL_ANNUAL = "groundwater_slope_vs_rainfall_annual_slope"
TEST_RAINFALL_MONTHLY = "groundwater_slope_vs_rainfall_monthly_slope"
# The geography check, beyond the three tests in CLAUDE.md (Syed approved it in Part 4)
TEST_SLOPE_LATITUDE = "groundwater_slope_vs_latitude"
TEST_TUBEWELLS_LATITUDE = "tubewells_per_100_km2_vs_latitude"
TEST_TUBEWELLS_HOLDING_LATITUDE = "groundwater_slope_vs_tubewells_holding_latitude_fixed"

# Map and PBS areas differ by more than 20% here (CLAUDE.md section 3), so test 1 is repeated without them
BOUNDARY_MISMATCH_DISTRICTS = ("Kalat", "Kharan", "Killa Abdullah", "Killa Saifullah", "Mastung",
                               "Shaheed Sikandarabad", "Sherani", "Zhob")

# Size words for a correlation, whichever its sign (Cohen's common guide)
MODERATE_CORRELATION = 0.3
STRONG_CORRELATION = 0.5

# GRACE series are meaningful only over regions at least about this large (Humphrey, Rodell and Eicker review, page 9)
GRACE_MEANINGFUL_AREA_KM2 = 200_000
LARGEST_DISTRICT_AREA_KM2 = 44_468  # Chagai, on the map

# The only wording allowed for this finding, and only under the rule in analysis.over_extraction_wording_allowed
OVER_EXTRACTION_SENTENCE = ("Districts with more tubewells are losing groundwater faster while rainfall shows no "
                            "matching pattern — consistent with over-extraction.")

# --- Forecasting ---
FORECAST_HORIZON_MONTHS = 60  # 1 to 5 years ahead; results are always reported per horizon year
FORECAST_INTERVAL_WIDTH = 0.80  # A model's band should hold the real value 8 times out of 10

# Values of the model column
MODEL_PROPHET = "prophet"
MODEL_ARIMA = "arima"
MODEL_SEASONAL_NAIVE = "seasonal_naive"
FORECAST_MODELS = (MODEL_PROPHET, MODEL_ARIMA, MODEL_SEASONAL_NAIVE)
MODEL_LABELS = {MODEL_PROPHET: "Prophet", MODEL_ARIMA: "ARIMA", MODEL_SEASONAL_NAIVE: "Seasonal-naive"}
# The model whose forecast the map, graphs and reports show. The other two are kept only for comparison.
# ARIMA was approved by the supervisor, Dr Raja Asif (reported by Syed on 14 November 2026), after the Part 5
# backtest found it had the lowest error of the three models in 28 of 35 districts (lower than Prophet's in 29).
# Every later part reads the model from here.
MODEL_SHOWN = MODEL_ARIMA
MODEL_SHOWN_APPROVAL = "approved by the supervisor, Dr Raja Asif (reported by Syed on 14 November 2026)"
MODELS_WITH_BAND = (MODEL_ARIMA, MODEL_PROPHET)  # Seasonal-naive gives a forecast only, with no band around it
# A band is called too narrow in a horizon year only if it held the real value this many percentage points less
# often than it promises. The reported forecasts overlap, so a smaller shortfall is within what chance would give.
BAND_COVERAGE_SLACK_POINTS = 5

# Cut-off points of the backtest: the last month a model may see before it forecasts the next 60.
# Strict split (Syed's decision in Part 5): every forecast from a tuning cut-off ends by 2017-05 and every
# reporting forecast starts in 2017-06, so no month is used both to choose a setting and to report accuracy.
TUNING_ORIGINS = ("2009-05", "2010-05", "2011-05", "2012-05")
REPORTING_ORIGINS = ("2017-05", "2018-05", "2019-05", "2020-05", "2021-05")

# Candidate settings, fixed before any accuracy was seen. For each model, the candidate with the lowest average
# RMSE on the tuning cut-offs is used for the reporting cut-offs and for the final forecast.
# Prophet: how freely the trend line may bend. 0.05 is the library's default; its documentation suggests 0.001 to 0.5.
PROPHET_CHANGEPOINT_PRIOR_SCALES = (0.001, 0.01, 0.05, 0.5)
# ARIMA: one candidate for each long-run behaviour, as (order, seasonal order, "c" for a constant term or "n" for none)
ARIMA_CANDIDATES = (
    ((0, 1, 1), (0, 1, 1, MONTHS_PER_YEAR), "n"),  # Both kinds of differencing: carries the latest trend forward
    ((1, 0, 0), (0, 1, 1, MONTHS_PER_YEAR), "n"),  # Seasonal differencing only: returns to last year's pattern
    ((1, 1, 1), (1, 0, 0, MONTHS_PER_YEAR), "n"),  # Ordinary differencing only: settles at a level
    ((1, 0, 0), (1, 0, 0, MONTHS_PER_YEAR), "c"),  # No differencing: returns to the long-run average
)

ARIMA_MAX_ITERATIONS = 200  # The library's default of 50 often stops a seasonal model before it has settled

FORECAST_RANDOM_SEED = 2026  # Prophet builds its band from random samples; a fixed seed makes every rerun identical
FORECAST_WORKERS = 3  # Districts fitted at the same time. Kept low: 6 used enough memory to crash Docker Desktop

# Many districts return to the same lowest value and stay there (found in Part 5). A real value this close to its
# district's lowest counts as "on the floor". A forecast is "below the floor" if it is any amount under that lowest
# value (Syed's decision, 14 November 2026); such forecasts are flagged, never changed.
FLOOR_MARGIN_MM = 0.5
# The district drawn in the accuracy report. Named before any result was seen: it is the provincial capital.
EXAMPLE_DISTRICT = "Quetta"

# --- Stress levels (Objective 2) ---
# A month's groundwater is ranked among the same district's real values for the same calendar month (Septembers
# with Septembers) over the full record: scipy.stats.percentileofscore(history, value, kind="mean").
# Forecast months use the forecast of MODEL_SHOWN and are compared with the real record only.
STRESS_PERCENTILE_KIND = "mean"
# Bands aligned with the US Drought Monitor classes, which NASA's GRACE-based drought indicators use
STRESS_SEVERE = "Severe"
STRESS_CRITICAL = "Critical"
STRESS_MODERATE = "Moderate"
STRESS_STABLE = "Stable"
STRESS_LEVELS = (STRESS_SEVERE, STRESS_CRITICAL, STRESS_MODERATE, STRESS_STABLE)  # Worst first
STRESS_SEVERE_BELOW = 10  # p < 10
STRESS_CRITICAL_BELOW = 20  # 10 <= p < 20
STRESS_MODERATE_UP_TO = 30  # 20 <= p <= 30; above 30 is Stable
STRESS_COLOURS = {STRESS_SEVERE: "#8B4513", STRESS_CRITICAL: "#D7301F", STRESS_MODERATE: "#FEC44F",
                  STRESS_STABLE: "#31A354"}
# A month within FLOOR_MARGIN_MM of its district's lowest real value, or under it, is flagged on_floor: there the
# percentile is decided by differences too small to mean anything. Its stress level is never changed (Syed's
# decision, 16 November 2026).

# --- Composite risk index (Objective 4) ---
# Each component is a percent rank across the districts, (rank - 1) / (districts - 1) x 100, so the worst district
# scores 100 and the best 0. The composite is the weighted average of the three components; rank 1 is the most urgent.
RISK_DEPLETION = "depletion_score"
RISK_RAINFALL_DEFICIT = "rainfall_deficit_score"
RISK_EXTRACTION = "extraction_score"
RISK_COMPONENTS = (RISK_DEPLETION, RISK_RAINFALL_DEFICIT, RISK_EXTRACTION)
RISK_COMPONENT_LABELS = {RISK_DEPLETION: "Depletion rate", RISK_RAINFALL_DEFICIT: "Rainfall deficit",
                         RISK_EXTRACTION: "Extraction pressure"}
RISK_WEIGHTS = {RISK_DEPLETION: 1, RISK_RAINFALL_DEFICIT: 1, RISK_EXTRACTION: 1}  # Equal weights, stated in the report
# Composite scores are rounded to this many decimal places. Scores that are equal on paper can differ in the
# computer's last digit (Duki 60.784313725490200, Kharan 60.784313725490193), which would split their tie by chance.
# Real differences between composite scores are always more than 0.1 points, so rounding this far changes no order.
RISK_SCORE_DECIMALS = 9
SENSITIVITY_WEIGHT = 2  # The sensitivity check gives each component this weight in turn, the other two keeping theirs
RISK_TOP_DISTRICTS = 10  # The sensitivity check reports how much the top 10 changes

# --- Charts ---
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
CHART_POINT_FLAGGED = "#eb6834"  # This pair was checked with a colour-blindness validator; shape also differs
# One colour and one marker shape per model. The three colours passed the same validator together (Part 5).
MODEL_COLOURS = {MODEL_PROPHET: CHART_POINT, MODEL_ARIMA: CHART_POINT_FLAGGED, MODEL_SEASONAL_NAIVE: "#1baf7a"}
MODEL_MARKERS = {MODEL_PROPHET: "o", MODEL_ARIMA: "s", MODEL_SEASONAL_NAIVE: "^"}
CHART_BAND_OPACITY = 0.22  # A model's band is drawn in the model's own colour, this faint
CHART_LABEL_GAP = 0.055  # Smallest gap between two names at the ends of lines, as a share of the chart's height
FASTEST_FALLING_TO_LABEL = 5
HIGHEST_VALUES_TO_LABEL = 2
# Where a point's name may go, tried in this order: right, left, above, below (shift in points, then alignment)
CHART_NAME_POSITIONS = ((6, 0, "left", "center"), (-6, 0, "right", "center"),
                        (0, 7, "center", "bottom"), (0, -7, "center", "top"))
CHART_POINT_CLEARANCE_PIXELS = 4
# Maps and the ranking chart (Part 6)
MAP_SIZE_INCHES = (9, 7)
MAP_GRID_SIZE_INCHES = (12, 9)
RANKING_CHART_SIZE_INCHES = (8, 10.5)
MAP_MARGIN_DEGREES = 0.3
# The fixed stress colours failed a colour-blindness check (Part 6): Severe's brown and Critical's red are hard to
# tell apart, and Critical against Stable is borderline. So the two worst levels also carry lines: more for worse.
STRESS_HATCHES = {STRESS_SEVERE: "xxx", STRESS_CRITICAL: "///", STRESS_MODERATE: None, STRESS_STABLE: None}
FLOOR_MARKER = "v"  # A downward triangle marks a district on the floor
# The validated sequential blue ramp (steps 100, 250, 400, 550 and 700): light = least urgent, dark = most urgent
RISK_MAP_RAMP = ("#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b")
# The three colours that passed the colour-blindness check together in Part 5, in the same order
RISK_COMPONENT_COLOURS = dict(zip(RISK_COMPONENTS, MODEL_COLOURS.values()))

# --- Settings kept outside the code, in .env (git-ignored) ---
ENV_FILE = PROJECT_ROOT / ".env"


def env_setting(name, env_file=ENV_FILE):
    """Take a setting's name; return its value from the environment or else from .env, or None if it is in neither.

    A real environment variable wins over the file.
    """
    if os.environ.get(name):
        return os.environ[name]
    if Path(env_file).exists():
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip() or None
    return None


# --- Database ---
MAINTENANCE_DATABASE = "postgres"  # PostgreSQL's built-in database, used only to create other databases
# On Windows a refused connection is noticed only when a time limit runs out (found in Part 7), so every connection
# attempt has one. The local database answers in well under a second.
DATABASE_CONNECT_TIMEOUT_SECONDS = 5
TEST_DATABASE_NAME = "groundwater_test"  # Tests use this one, so they can never touch the real data
MAP_SRID = 4326  # The code for longitude/latitude coordinates (EPSG:4326)
SQUARE_METRES_PER_KM2 = 1_000_000

# --- Map shapes ---
# Total map area recorded when the boundaries were verified (29 Oct 2026); PostGIS must agree with it
MAP_TOTAL_AREA_KM2 = 346_510
MAP_AREA_TOLERANCE_PERCENT = 0.5
# How far a simplified border may move from the real one, in degrees (0.001 degree is about 100 m here).
# Chosen by measurement: docs/parts/part-02-postgres-postgis.md compares the values tried.
SIMPLIFY_TOLERANCE_DEGREES = 0.001
MAX_SIMPLIFIED_AREA_CHANGE_PERCENT = 0.5
GEOJSON_DECIMALS = 4  # Decimal places sent to the website; 4 is about 10 m
MAX_BOUNDARIES_KB = 300

# --- One-command pipeline (Part 7) ---
RUN_SUCCESS = "success"  # Values of pipeline_runs.status
RUN_FAILED = "failed"

# --- Satellite updates (Part 7): the same method as earthengine/extract_balochistan_gee.js ---
EE_PROJECT_SETTING = "EE_PROJECT"  # The .env setting naming the Google Cloud project registered for Earth Engine
EE_GROUNDWATER_COLLECTION = "NASA/GLDAS/V022/CLSM/G025/DA1D"
EE_GROUNDWATER_BAND = "GWS_tavg"
EE_RAINFALL_COLLECTION = "UCSB-CHG/CHIRPS/PENTAD"
EE_RAINFALL_BAND = "precipitation"
EE_DISTRICTS_COLLECTION = "projects/sat-io/open-datasets/FAO/GAUL/GAUL_2024_L2"
EE_COUNTRY = "Pakistan"
EE_PROVINCE_NAMES = ("Balochistan", "Baluchistan")  # GAUL may use either spelling
EE_DISSOLVE_ERROR_MARGIN_M = 10  # Joins a district stored as several pieces into one shape
# Each dataset is averaged on its own pixel size (GLDAS 0.25 degree, CHIRPS 0.05 degree), as the verified v2 files
# were: Part 7 reproduced their values exactly with these two numbers (Syed's decision to match v2, Part 7). Pixels
# only partly inside a district count by the share inside, so no district is ever empty.
EE_GROUNDWATER_SCALE_M = 27830
EE_RAINFALL_SCALE_M = 5566
EE_TILE_SCALE = 4
EE_MONTHS_PER_REQUEST = 12  # One year per request: 420 rows, far below Earth Engine's limit of 5,000 per answer
EE_REQUEST_WORKERS = 3  # Requests sent at the same time
# CHIRPS pentads (5-day totals) start on days 1, 6, 11, 16, 21 and 26; the one starting on the 26th ends the month
LAST_PENTAD_START_DAY = 26
UPDATE_DIFFERENCE_MM = 0.01  # The comparison counts values that differ from the copy in use by more than this
UPDATE_RECORD_NAME = "extraction.json"  # Saved with each update: when and how it was made, and the comparison

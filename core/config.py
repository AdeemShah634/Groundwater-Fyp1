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
RELIABLE_HORIZON_REPORT = REPORTS_DIR / "reliable-horizon.md"  # The reliable horizon H (step S3)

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

# Values of trends.variable. Rainfall has two: whole-year totals decide evidence test 3 (decided in Part 4);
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
# The geography check, beyond the three tests in CLAUDE.md (approved in Part 4)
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

# Values of the model column. Since BUILD_PLAN_V3 (26 November 2026): two forecasting models and two yardsticks. The
# four other models of steps A6 and A8 were removed; their record is in docs/reports/forecast-review.md.
MODEL_PROPHET = "prophet"
MODEL_ARIMA = "arima"
MODEL_SEASONAL_NAIVE = "seasonal_naive"
MODEL_AVERAGE_YEAR = "average_year"  # Shown as "Normal year": each calendar month's past average (added in step A6)
FORECAST_MODELS = (MODEL_PROPHET, MODEL_ARIMA, MODEL_SEASONAL_NAIVE, MODEL_AVERAGE_YEAR)
# The model shown is one of these two. Seasonal-naive and the normal year are yardsticks: simple forecasts a model
# must beat, never shown as a forecast.
FORECASTING_MODELS = (MODEL_ARIMA, MODEL_PROPHET)
MODEL_LABELS = {MODEL_PROPHET: "Prophet", MODEL_ARIMA: "ARIMA", MODEL_SEASONAL_NAIVE: "Seasonal-naive",
                MODEL_AVERAGE_YEAR: "Normal year"}
# The names the website's model comparison page uses, in plain words for a short presentation (the project owner's
# choice, step F2). The reports and every other screen keep MODEL_LABELS.
MODEL_PLAIN_LABELS = {**MODEL_LABELS, MODEL_SEASONAL_NAIVE: "Same as last year (simple guess)",
                      MODEL_AVERAGE_YEAR: "Normal year (simple guess)"}
# The model whose forecast the graphs and reports show. The others are kept only for comparison.
# History: the original plan named Prophet. Part 5 chose ARIMA after the reporting results had been seen (approved
# 14 November 2026). Steps A6 and A8 tested five more models, and from 23 November 2026 the average of the best two was
# shown. BUILD_PLAN_V3 (26 November 2026) kept ARIMA and Prophet only, with two yardsticks, and the Part 5 rule chose
# ARIMA again (docs/reports/forecast-review.md, "Other models tried"). Every later part reads the model from here. If
# it changes, rewrite the three texts below and USER_NOTES["forecast"] together.
MODEL_SHOWN = MODEL_ARIMA
# How the model shown was chosen, in the words the reports and the website use
MODEL_SHOWN_CHOICE = ("chosen by the Part 5 rule: of ARIMA and Prophet, the lower score on the choosing cut-offs, "
                      "confirmed on the reporting cut-offs; both scores were already known when the rule was applied")
MODEL_SHOWN_HISTORY = ("The original plan named Prophet as the main model; Part 5 chose ARIMA after the results on the "
                       "reporting cut-offs had been seen. Later reviews tested five more models, and for a time the "
                       "average of two of them was shown: its error was a little lower than ARIMA's on both groups of "
                       "cut-offs. The project was then simplified to ARIMA and Prophet, so that every model shown can "
                       "be explained and checked, and the same rule chose ARIMA again (the other models are recorded "
                       "in docs/reports/forecast-review.md). The accuracy reported above is that of the winner of "
                       "these comparisons, which flatters it a little.")
# Seasonal-naive gives a forecast only, with no band around it; every other model gives an 80% band
MODELS_WITH_BAND = tuple(model for model in FORECAST_MODELS if model != MODEL_SEASONAL_NAIVE)
# A band is called too narrow in a horizon year only if it held the real value this many percentage points less
# often than it promises. The reported forecasts overlap, so a smaller shortfall is within what chance would give.
BAND_COVERAGE_SLACK_POINTS = 5

# Cut-off points of the backtest: the last month a model may see before it forecasts the next 60.
# Strict split (decided in Part 5): every forecast from a tuning cut-off ends by 2017-05 and every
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
# value (decided 14 November 2026); such forecasts are flagged, never changed.
FLOOR_MARGIN_MM = 0.5
# The district drawn in the accuracy report. Named before any result was seen: it is the provincial capital.
EXAMPLE_DISTRICT = "Quetta"

# --- The reliable horizon H (BUILD_PLAN_V3 step S3) ---
# How many forecast months, from month 1 on, the forecast passed the rule below without a gap. The rule was fixed on
# 27 November 2026 and committed before it was run on the real data. Already seen then:
# the errors per horizon year and over all 60 months (step S2). Not yet computed then: any 3-month figure.
# The forecast months are split into blocks of RELIABLE_BLOCK_MONTHS (months 1-3, 4-6, ..., 58-60). A block is
# reliable only if, on both groups of cut-offs, the model shown
#   (a) has a lower RMSE than every yardstick in at least RELIABLE_MIN_DISTRICTS of the 35 districts, the same districts
#       beating all of them (the reading the project owner approved; a tie is no win), and
#   (b) has an 80% band that held the real value at least RELIABLE_MIN_COVERAGE_PCT % of the time, all districts,
#       cut-offs and months of the block counted together.
# H is the end of the last reliable block, counting from month 1 without a gap: 0 when months 1 to 3 are not reliable.
RELIABLE_BLOCK_MONTHS = 3
RELIABLE_YARDSTICKS = (MODEL_SEASONAL_NAIVE, MODEL_AVERAGE_YEAR)
RELIABLE_MIN_DISTRICTS = 18
RELIABLE_MIN_COVERAGE_PCT = 70
# The 2022 floods: one extra table leaves out the forecast months from this month on, as an explanation only. H and
# every official figure use all months.
FLOOD_FIRST_MONTH = "2022-07"
# H: the rule's result on the saved results, kept here so that any change after new data is a deliberate decision. It
# is never set by hand: a test recomputes it from the saved backtest and fails if the two differ. 0 since 27 November
# 2026: months 1 to 3 already fail on the choosing cut-offs, where ARIMA beat both yardsticks in only 12 of 35
# districts (the normal year beat it in 22); on the reporting cut-offs they pass (20 districts, band 97%).
RELIABLE_HORIZON_MONTHS = 0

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
# percentile is decided by differences too small to mean anything. Its stress level is never changed
# (decided 16 November 2026).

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
# One colour and one marker shape per model. The colours are the validated categorical palette's slots 1 to 4, in
# its fixed order: every neighbouring pair passed the colour-blindness validator (step A6, as in Part 5). Pairs that
# are not neighbours can look alike, so every chart also names each line and gives each model its own marker shape.
MODEL_COLOURS = {MODEL_PROPHET: CHART_POINT, MODEL_ARIMA: CHART_POINT_FLAGGED, MODEL_SEASONAL_NAIVE: "#1baf7a",
                 MODEL_AVERAGE_YEAR: "#eda100"}
MODEL_MARKERS = {MODEL_PROPHET: "o", MODEL_ARIMA: "s", MODEL_SEASONAL_NAIVE: "^", MODEL_AVERAGE_YEAR: "X"}
CHART_BAND_OPACITY = 0.22  # A model's band is drawn in the model's own colour, this faint
CHART_LABEL_GAP = 0.055  # Smallest gap between two names at the ends of lines, as a share of the chart's height
CHART_MAX_LINE_NAMES = 4  # More lines than this are named by the legend alone: their end names would crowd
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
DATABASE_HELP = "Open Docker Desktop, wait for 'Engine running', then run: docker compose up -d --wait"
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

# --- Satellite updates (Part 7): the same method as earthengine/extract_balochistan_gee_v3_latest.js ---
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
# were: Part 7 reproduced their values exactly with these two numbers (decided in Part 7, to match v2). Pixels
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

# --- The web API and the website (step A1) ---
PROJECT_TITLE = "Groundwater Sustainability Monitoring & Forecasting System for Balochistan"
API_PREFIX = "/api"
API_VERSION = "A1"
API_GZIP_MINIMUM_BYTES = 1000  # Answers larger than this are sent compressed
API_RESPONSE_TARGET_MS = 300  # CLAUDE.md section 7b: a typical answer within this time on the laptop

# --- Starting the dashboard: scripts/start_demo.py (the browser tests use it too) ---
# The FYP-I version has ports of its own (the database's is in docker-compose.yml and .env), so it never meets
# another server on this laptop
API_PORT = 8001  # The API. web/vite.config.js passes /api/... here; a test keeps the two equal
WEB_PORT = 4174  # The built website (Vite's preview server)
DEMO_START_TIMEOUT_SECONDS = 60  # How long a server may take to answer before the start is called failed
# Which satellite files the results come from, in words, shown beside "data last updated"
DATA_FILES_LABEL = ("the verified v2 extraction" if SATELLITE_DIR == RAW_DIR
                    else f"the satellite update saved for {SATELLITE_DIR.name}")
# The past forecasts the model comparison page draws beside what really happened (step A6): every second reporting
# cut-off, so that three forecasts cover the reporting months between them
TRACK_RECORD_ORIGINS = REPORTING_ORIGINS[::2]
# Notes shown wherever results reach users (the website's pages), defined once so every screen says the same. CLAUDE.md: stored water, never water-table depth; district averages; never "caused by"; never "AI".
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

# --- The website's pages (step F2): Overview, Dataset Explorer, About ---
# The three datasets the project joins, as the Overview counts them
DATASETS = ("Groundwater storage", "Rainfall", "Demand: population and tubewells")
# Every source, for the About page: what it gives and where to find it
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
# What a district's demand figures mean where PBS counts it differently from the map (scripts/prepare_demand_data.py
# makes the figures; these only explain them). {districts} is filled with the districts PBS counts as one.
DEMAND_NOTES = {
    "shared": "PBS counts {districts} as one district, so both show the combined PBS figures, spread over their "
              "combined map area.",
    "estimated": "PBS has no tubewell count for this district: the number is estimated from Jaffarabad's tubewells per "
                 "km² and flagged.",
    "no_ownership": "PBS gives no ownership figure for this district: shown as –, never as zero.",
}
# Facts about single districts that the stored figures cannot show by themselves
DISTRICT_DATA_NOTES = {
    "Lasbela": "Hub is not a separate district on the map or in the PBS figures: it is counted inside Lasbela.",
    "Shaheed Sikandarabad": "PBS calls this district Surab.",
}
# The names of the two downloads (CSV) the Dataset Explorer offers
DOWNLOAD_NAMES = {"monthly": "balochistan_groundwater_rainfall_monthly.csv",
                  "demand": "balochistan_demand_by_district.csv"}

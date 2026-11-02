"""Every constant in the project, defined once. Other files import from here."""

from pathlib import Path

# --- Paths ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "docs" / "reports"

GROUNDWATER_CSV = RAW_DIR / "balochistan_groundwater_monthly.csv"
RAINFALL_CSV = RAW_DIR / "balochistan_rainfall_monthly.csv"
DISTRICTS_GEOJSON = RAW_DIR / "balochistan_districts.geojson"
POPULATION_CSV = RAW_DIR / "balochistan_population_census_2023.csv"
TUBEWELLS_CSV = RAW_DIR / "balochistan_tubewells_agri_census_2024.csv"
OWNERSHIP_CSV = RAW_DIR / "balochistan_tubewell_ownership_agri_census_2024.csv"
CHECKSUMS_FILE = RAW_DIR / "CHECKSUMS.txt"
COMBINED_CSV = PROCESSED_DIR / "combined_monthly.csv"
DEMAND_CSV = PROCESSED_DIR / "demand_by_district.csv"
DATA_QUALITY_REPORT = REPORTS_DIR / "part-01-data-quality.md"

# --- Districts: exact map spelling, alphabetical, so district_id = position + 1 ---
DISTRICT_NAMES = (
    "Awaran", "Barkhan", "Chagai", "Chaman", "Dera Bugti", "Duki", "Gwadar", "Harnai", "Jaffarabad",
    "Jhal Magsi", "Kachhi", "Kalat", "Kech", "Kharan", "Khuzdar", "Killa Abdullah", "Killa Saifullah",
    "Kohlu", "Lasbela", "Lehri", "Loralai", "Mastung", "Musakhel", "Nasirabad", "Nushki", "Panjgur",
    "Pishin", "Quetta", "Shaheed Sikandarabad", "Sherani", "Sibi", "Sohbatpur", "Washuk", "Zhob", "Ziarat",
)

# --- Satellite coverage ---
FIRST_MONTH = "2003-02"
LAST_MONTH = "2026-05"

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

# --- Database ---
ENV_FILE = PROJECT_ROOT / ".env"
MAINTENANCE_DATABASE = "postgres"  # PostgreSQL's built-in database, used only to create other databases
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

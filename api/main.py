"""The read-only web API. It serves the results the pipeline saved, as JSON, and calculates nothing; only what the
dashboard's four pages need.

Start it from the project root:  .\\.venv\\Scripts\\python.exe -m uvicorn api.main:app --port 8001
Then open http://127.0.0.1:8001/docs for the automatic documentation (that page loads its look from the internet).
"""

import logging
import threading
from contextlib import asynccontextmanager
from enum import Enum

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy.exc import OperationalError

from api import schemas
from core import config, dataset, db, model_choice

logger = logging.getLogger(__name__)

# The forecasting models a visitor may ask for; /docs lists them
Model = Enum("Model", {model: model for model in config.FORECAST_MODELS}, type=str)


# --- Answers that change only when the pipeline runs ---

def build_meta(connection):
    """Return the facts, labels and colours the website needs before it shows anything."""
    return {
        "title": config.PROJECT_TITLE,
        "data_files": config.DATA_FILES_LABEL,
        **db.read_coverage(connection),
        "horizon_months": config.FORECAST_HORIZON_MONTHS,
        "model_shown": config.MODEL_SHOWN,
        "models": [{"model": model, "label": config.MODEL_LABELS[model], "plain_label": config.MODEL_PLAIN_LABELS[model],
                    "colour": config.MODEL_COLOURS[model],
                    "marker": config.MODEL_MARKERS[model], "has_band": model in config.MODELS_WITH_BAND,
                    "is_model_shown": model == config.MODEL_SHOWN,
                    "is_yardstick": model not in config.FORECASTING_MODELS}
                   for model in model_choice.MODELS],
        "interval_width": config.FORECAST_INTERVAL_WIDTH,
        "floor_margin_mm": config.FLOOR_MARGIN_MM,
        "grace_gap": [config.GRACE_GAP_FIRST_MONTH, config.GRACE_GAP_LAST_MONTH],
        "band_opacity": config.CHART_BAND_OPACITY,
        "last_run": db.read_latest_run(connection),
        "source_line": config.SOURCE_LINE,
        "notes": config.USER_NOTES,
        "datasets": list(config.DATASETS),
        "sources": list(config.DATA_SOURCES),
    }


def build_model_comparison(connection):
    """Return the comparison of the forecasting models from the stored backtest."""
    return model_choice.comparison(db.read_backtest_results(connection), db.read_model_accuracy(connection))


def build_dataset(connection):
    """Return every district's data at a glance (the Dataset Explorer and the Overview)."""
    return dataset.district_rows(db.read_monthly(connection, db.groundwater_monthly),
                                 db.read_monthly(connection, db.rainfall_monthly), db.read_trends(connection),
                                 db.read_demand(connection), db.read_district_list(connection))


def build_monthly_csv(connection):
    """Return every district's months as CSV text: the cleaned groundwater and rainfall dataset."""
    return dataset.monthly_csv(db.read_monthly(connection, db.groundwater_monthly),
                               db.read_monthly(connection, db.rainfall_monthly), db.read_district_list(connection))


def build_demand_csv(connection):
    """Return the demand figures of every district as CSV text."""
    return dataset.demand_csv(db.read_demand(connection), db.read_district_list(connection))


CACHED = {"meta": build_meta, "districts": db.read_district_list, "boundaries": db.read_boundaries_geojson,
          "model_accuracy": build_model_comparison, "dataset": build_dataset, "monthly_csv": build_monthly_csv,
          "demand_csv": build_demand_csv}


class ResultCache:
    """Keeps the CACHED answers until the run log records a newer successful run, so the website stays fast and
    still shows new data after an update. A database rebuilt with python -m core.db alone records no run: restart
    the API after one."""

    def __init__(self):
        self.lock = threading.Lock()
        self.run_id = None
        self.answers = {}

    def get(self, connection, name):
        """Take a connection and an answer's name in CACHED; return the answer, building it if needed."""
        latest = db.read_latest_run(connection)
        run_id = latest["run_id"] if latest else None
        with self.lock:
            if run_id != self.run_id:
                self.answers.clear()
                self.run_id = run_id
            if name not in self.answers:
                self.answers[name] = CACHED[name](connection)
            return self.answers[name]


# --- Requests ---

def open_connection(request: Request):
    """Give one request a connection from the pool; it goes back to the pool afterwards."""
    with request.app.state.engine.connect() as connection:
        yield connection


def cached(request, connection, name):
    """Return the answer called name from this API's cache."""
    return request.app.state.cache.get(connection, name)


def no_such_district(district_id):
    """Return the error for a district_id that is not stored."""
    return HTTPException(404, f"No district with id {district_id}. Ids run from 1 to {len(config.DISTRICT_NAMES)}.")


router = APIRouter(prefix=config.API_PREFIX)


@router.get("/meta", response_model=schemas.Meta,
            summary="What the data covers, when it was last updated, and the labels and colours to show")
def meta(request: Request, connection=Depends(open_connection)):
    return cached(request, connection, "meta")


@router.get("/districts", response_model=list[schemas.District], summary="The 35 districts, in district_id order")
def district_list(request: Request, connection=Depends(open_connection)):
    return cached(request, connection, "districts")


@router.get("/boundaries", response_class=Response, responses={200: {"content": {"application/geo+json": {}}}},
            summary="The district shapes for the study-area drawing: GeoJSON, simplified for the web")
def boundaries(request: Request, connection=Depends(open_connection)):
    return Response(cached(request, connection, "boundaries"), media_type="application/geo+json")


@router.get("/districts/{district_id}/monthly", response_model=schemas.MonthlySeries,
            summary="One district's real months: groundwater, rainfall, quality flags and floor months")
def district_monthly(district_id: int = Path(ge=1), connection=Depends(open_connection)):
    series = db.read_district_monthly(connection, district_id)
    if series is None:
        raise no_such_district(district_id)
    return {"district_id": district_id, **series}


@router.get("/districts/{district_id}/forecast", response_model=schemas.ForecastSeries,
            summary="One district's 60-month forecast, from the model shown unless another model is asked for")
def district_forecast(district_id: int = Path(ge=1), model: Model = Query(Model(config.MODEL_SHOWN)),
                      connection=Depends(open_connection)):
    series = db.read_district_forecast(connection, district_id, model.value)
    if series is None:
        raise no_such_district(district_id)
    return {"district_id": district_id, "model": model.value, "is_model_shown": model.value == config.MODEL_SHOWN,
            **series}


@router.get("/districts/{district_id}/track-record", response_model=schemas.TrackRecord,
            summary="One district's past forecasts beside what really happened, from the reporting cut-offs the "
                    "dashboard shows")
def district_track_record(district_id: int = Path(ge=1), model: Model = Query(Model(config.MODEL_SHOWN)),
                          connection=Depends(open_connection)):
    rows = db.read_district_backtest(connection, district_id, model.value, config.TRACK_RECORD_ORIGINS)
    if rows.empty:
        raise no_such_district(district_id)
    return {"district_id": district_id, "model": model.value, "cutoffs": model_choice.track_record(rows)}


@router.get("/model-accuracy", response_model=schemas.ModelComparison,
            summary="Every forecasting model compared on the backtest, and why the model shown was chosen")
def model_accuracy(request: Request, connection=Depends(open_connection)):
    return cached(request, connection, "model_accuracy")


@router.get("/dataset", response_model=schemas.Dataset,
            summary="Every district's data at a glance: the newest 12 months against the long-term average, the "
                    "trend, the floor, how complete the data are, and the demand figures")
def dataset_overview(request: Request, connection=Depends(open_connection)):
    return cached(request, connection, "dataset")


def csv_download(text, name):
    """Take CSV text and a file name; return it as a file the browser saves."""
    return Response(text, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/download/monthly.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}},
            summary="Download every district's months as CSV: the cleaned groundwater and rainfall dataset")
def download_monthly(request: Request, connection=Depends(open_connection)):
    return csv_download(cached(request, connection, "monthly_csv"), config.DOWNLOAD_NAMES["monthly"])


@router.get("/download/demand.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}},
            summary="Download the demand figures (population 2023, tubewells 2024) of every district as CSV")
def download_demand(request: Request, connection=Depends(open_connection)):
    return csv_download(cached(request, connection, "demand_csv"), config.DOWNLOAD_NAMES["demand"])


def database_unreachable(request: Request, error: OperationalError):
    """Answer 503 (service unavailable) with what to do, when the database cannot be reached."""
    logger.warning("The database could not be reached for %s: %s", request.url.path, error.orig)
    return JSONResponse(status_code=503, content={"detail": f"The database cannot be reached. {config.DATABASE_HELP}"})


# --- The app ---

def warm(app):
    """Build every cached answer once at start-up, so the first visitor does not wait. A database that cannot be
    reached is only logged: the API still starts, and answers 503 until the database is back."""
    try:
        with app.state.engine.connect() as connection:
            for name in CACHED:
                app.state.cache.get(connection, name)
    except OperationalError as error:
        logger.warning("The database could not be reached at start-up: %s. %s", error.orig, config.DATABASE_HELP)


@asynccontextmanager
async def lifespan(app):
    """Open one pool of database connections when the API starts, and close it when the API stops."""
    app.state.engine = db.get_engine(app.state.database_url)
    if app.state.warm_cache:
        warm(app)
    yield
    app.state.engine.dispose()


def create_app(database_url=None, warm_cache=True):
    """Take a database address (default: DATABASE_URL from .env) and whether to build the cached answers at
    start-up; return the web API."""
    app = FastAPI(title=f"{config.PROJECT_TITLE} — API", version=config.API_VERSION, lifespan=lifespan,
                  description="Read-only access to the results the pipeline saved: districts, monthly groundwater "
                              "and rainfall, forecasts, past forecasts, model accuracy, every district's data at a "
                              "glance and the cleaned dataset as CSV downloads. "
                              "Groundwater is stored water in mm, not the depth to the water table; every value is "
                              "an average over the whole district.")
    app.state.database_url = database_url
    app.state.warm_cache = warm_cache
    app.state.cache = ResultCache()
    app.add_middleware(GZipMiddleware, minimum_size=config.API_GZIP_MINIMUM_BYTES)
    app.add_exception_handler(OperationalError, database_unreachable)
    app.include_router(router)
    app.add_api_route("/", lambda: RedirectResponse("/docs"), include_in_schema=False)
    return app


app = create_app()

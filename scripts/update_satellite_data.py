import argparse
import json
import logging
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import ee
import pandas as pd
from shapely.geometry import shape

from core import clean, config

logger = logging.getLogger(__name__)

GROUNDWATER = "groundwater"
RAINFALL = "rainfall"
SOURCES = {
    GROUNDWATER: {"collection": config.EE_GROUNDWATER_COLLECTION, "band": config.EE_GROUNDWATER_BAND,
                  "scale": config.EE_GROUNDWATER_SCALE_M, "value": "gws_mm", "count": "days_in_data",
                  "file": config.GROUNDWATER_CSV.name},
    RAINFALL: {"collection": config.EE_RAINFALL_COLLECTION, "band": config.EE_RAINFALL_BAND,
               "scale": config.EE_RAINFALL_SCALE_M, "value": "rain_mm", "count": "pentads_in_data",
               "file": config.RAINFALL_CSV.name},
}


class UpdateError(Exception):
    pass


def connect(project):
    try:
        ee.Initialize(project=project)
    except Exception as error:
        raise UpdateError("Earth Engine refused the connection. Sign in once with: .\\.venv\\Scripts\\earthengine.exe "
                          "authenticate --auth_mode localhost, and check EE_PROJECT in .env. "
                          f"Earth Engine said: {error}") from error


def newest_dates():
    def newest(kind):
        images = ee.ImageCollection(SOURCES[kind]["collection"])
        return ee.Date(images.aggregate_max("system:time_start")).format("YYYY-MM-dd")
    return ee.List([newest(GROUNDWATER), newest(RAINFALL)]).getInfo()


def districts_on_server():
    raw = (ee.FeatureCollection(config.EE_DISTRICTS_COLLECTION)
           .filter(ee.Filter.eq("gaul0_name", config.EE_COUNTRY))
           .filter(ee.Filter.inList("gaul1_name", list(config.EE_PROVINCE_NAMES))))

    def one_district(name):
        parts = raw.filter(ee.Filter.eq("gaul2_name", name))
        return ee.Feature(parts.geometry().dissolve(ee.ErrorMargin(config.EE_DISSOLVE_ERROR_MARGIN_M)),
                          {"district": name, "gaul2_code": parts.first().get("gaul2_code")})

    return ee.FeatureCollection(raw.aggregate_array("gaul2_name").distinct().sort().map(one_district))


def monthly_on_server(kind, first_month, month_count, districts):
    source = SOURCES[kind]
    images = ee.ImageCollection(source["collection"]).select(source["band"])
    start = ee.Date(first_month + "-01")

    def one_month(offset):
        month_start = start.advance(offset, "month")
        month_images = images.filterDate(month_start, month_start.advance(1, "month"))
        month_image = month_images.mean() if kind == GROUNDWATER else month_images.sum()
        count = month_images.size()
        averages = month_image.reduceRegions(collection=districts, reducer=ee.Reducer.mean(),
                                             scale=source["scale"], tileScale=config.EE_TILE_SCALE)
        return averages.map(lambda feature: ee.Feature(None, {
            "district": feature.get("district"), "gaul2_code": feature.get("gaul2_code"),
            "month": month_start.format("YYYY-MM"), source["value"]: feature.get("mean"), source["count"]: count}))

    return ee.FeatureCollection(ee.List.sequence(0, month_count - 1).map(one_month)).flatten()


def fetch_monthly(kind, last_month):
    districts = districts_on_server()

    def download(chunk):
        first_month, month_count = chunk
        features = monthly_on_server(kind, first_month, month_count, districts).getInfo()["features"]
        return [feature["properties"] for feature in features]

    chunks = month_chunks(config.FIRST_MONTH, last_month, config.EE_MONTHS_PER_REQUEST)
    with ThreadPoolExecutor(max_workers=config.EE_REQUEST_WORKERS) as pool:
        return [row for rows in pool.map(download, chunks) for row in rows]


def fetch_boundaries():
    return districts_on_server().getInfo()["features"]


def newest_complete_month(newest_daily_image, newest_pentad):
    daily = pd.Timestamp(newest_daily_image)
    groundwater_month = daily.to_period("M") - (0 if daily.is_month_end else 1)
    pentad = pd.Timestamp(newest_pentad)
    rainfall_month = pentad.to_period("M") - (0 if pentad.day >= config.LAST_PENTAD_START_DAY else 1)
    return str(min(groundwater_month, rainfall_month))


def month_chunks(first_month, last_month, size):
    months = pd.period_range(first_month, last_month, freq="M")
    return [(str(months[start]), len(months[start:start + size])) for start in range(0, len(months), size)]


def monthly_table(rows, kind):
    source = SOURCES[kind]
    columns = ["district", "gaul2_code", "month", source["value"], source["count"]]
    return pd.DataFrame(rows, columns=columns).sort_values(["district", "month"], ignore_index=True)


def boundaries_geojson(features):
    kept = []
    for feature in sorted(features, key=lambda feature: feature["properties"]["district"]):
        name, geometry = feature["properties"]["district"], feature["geometry"]
        if geometry["type"] not in ("Polygon", "MultiPolygon"):
            raise UpdateError(f"{name}: Earth Engine returned a {geometry['type']}, not a polygon")
        kept.append({"type": "Feature",
                     "properties": {"district": name, "gaul2_code": feature["properties"].get("gaul2_code")},
                     "geometry": {"type": geometry["type"], "coordinates": geometry["coordinates"]}})
    return {"type": "FeatureCollection", "features": kept}


def write_set(folder, groundwater, rainfall, boundaries):
    folder.mkdir(parents=True)
    groundwater.to_csv(folder / SOURCES[GROUNDWATER]["file"], index=False, lineterminator="\n")
    rainfall.to_csv(folder / SOURCES[RAINFALL]["file"], index=False, lineterminator="\n")
    (folder / config.DISTRICTS_GEOJSON.name).write_text(json.dumps(boundaries), encoding="utf-8", newline="\n")


def check_set(folder, last_month):
    groundwater = clean.load_monthly(folder / SOURCES[GROUNDWATER]["file"])
    rainfall = clean.load_monthly(folder / SOURCES[RAINFALL]["file"])
    clean.validate_monthly(groundwater, SOURCES[GROUNDWATER]["value"], SOURCES[GROUNDWATER]["count"], last_month)
    clean.validate_monthly(rainfall, SOURCES[RAINFALL]["value"], SOURCES[RAINFALL]["count"], last_month)
    clean.validate_boundaries(folder / config.DISTRICTS_GEOJSON.name)
    clean.check_usable(clean.build_combined(groundwater, rainfall))


def compare_monthly(new, current, value_column):
    shared = new.merge(current, on=["district", "month"], suffixes=("_new", "_current"))
    difference = (shared[f"{value_column}_new"] - shared[f"{value_column}_current"]).abs()
    largest = shared.loc[difference.idxmax()]
    return {"shared_rows": len(shared), "new_rows": len(new) - len(shared),
            "largest_difference_mm": float(difference.max()),
            "largest_difference_at": f"{largest['district']} {largest['month']}",
            "rows_differing": int((difference > config.UPDATE_DIFFERENCE_MM).sum())}


def compare_boundaries(new_geojson, current_geojson):
    def shapes(path):
        return {feature["properties"]["district"]: shape(feature["geometry"])
                for feature in json.loads(Path(path).read_text(encoding="utf-8"))["features"]}

    new, current = shapes(new_geojson), shapes(current_geojson)
    changes = {name: new[name].symmetric_difference(current[name]).area / current[name].area * 100 for name in current}
    district = max(changes, key=changes.get)
    return {"largest_shape_change_percent": changes[district], "district": district}


def compare_set(folder):
    return {
        kind: compare_monthly(clean.load_monthly(folder / source["file"]), clean.load_monthly(current_file),
                              source["value"])
        for (kind, source), current_file in zip(SOURCES.items(), (config.GROUNDWATER_CSV, config.RAINFALL_CSV))
    } | {"boundaries": compare_boundaries(folder / config.DISTRICTS_GEOJSON.name, config.DISTRICTS_GEOJSON)}


def extraction_record(last_month, newest_daily_image, newest_pentad, comparison):
    return {
        "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "made_by": "scripts/update_satellite_data.py, with the method of earthengine/extract_balochistan_data.js",
        "first_month": config.FIRST_MONTH,
        "last_month": last_month,
        "newest_daily_groundwater_image": newest_daily_image,
        "newest_rainfall_pentad": newest_pentad,
        "groundwater": f"{config.EE_GROUNDWATER_COLLECTION}, band {config.EE_GROUNDWATER_BAND}: monthly mean of the "
                       f"daily images, averaged over each district at {config.EE_GROUNDWATER_SCALE_M:,} m",
        "rainfall": f"{config.EE_RAINFALL_COLLECTION}, band {config.EE_RAINFALL_BAND}: monthly sum of the pentads, "
                    f"averaged over each district at {config.EE_RAINFALL_SCALE_M:,} m",
        "districts": f"{config.EE_DISTRICTS_COLLECTION} ({config.EE_COUNTRY}, {' or '.join(config.EE_PROVINCE_NAMES)})",
        "tile_scale": config.EE_TILE_SCALE,
        "compared_with": f"{config.SATELLITE_DIR.relative_to(config.PROJECT_ROOT).as_posix()}/, which ends in "
                         f"{config.LAST_MONTH}",
        "comparison": comparison,
    }


def show_result(comparison):
    for kind in SOURCES:
        result = comparison[kind]
        logger.info("%s: %d new rows. Largest difference from the files in use: %.6f mm (%s).", kind.capitalize(),
                    result["new_rows"], result["largest_difference_mm"], result["largest_difference_at"])
    shapes = comparison["boundaries"]
    logger.info("District shapes: largest change %.4f%% of the area (%s).", shapes["largest_shape_change_percent"],
                shapes["district"])


def save_update(staging, record):
    target = config.SATELLITE_UPDATES_DIR / record["last_month"]
    if target.exists():
        raise UpdateError(f"{target} already exists, and a saved update is never changed")
    (staging / config.UPDATE_RECORD_NAME).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8",
                                                     newline="\n")
    shutil.copytree(staging, target)
    clean.ensure_checksums(target, target / config.CHECKSUMS_FILE.name)
    return target


def run_pipeline_process():
    subprocess.run([sys.executable, "-m", "scripts.run_pipeline"], check=True, cwd=config.PROJECT_ROOT)


def update(check_only=False):
    project = config.env_setting(config.EE_PROJECT_SETTING)
    if not project:
        raise UpdateError(f"{config.EE_PROJECT_SETTING} is not set in .env. Add the Google Cloud project registered "
                          "for Earth Engine (shown at the top right of the Earth Engine Code Editor).")
    connect(project)
    newest_daily_image, newest_pentad = newest_dates()
    last_month = newest_complete_month(newest_daily_image, newest_pentad)
    logger.info("Newest daily groundwater image %s, newest rainfall pentad %s: newest complete month %s. The files in "
                "use end in %s.", newest_daily_image, newest_pentad, last_month, config.LAST_MONTH)
    if last_month <= config.LAST_MONTH and not check_only:
        logger.info("No newer complete month, so nothing was downloaded or changed.")
        return None

    with tempfile.TemporaryDirectory() as temporary:
        staging = Path(temporary) / last_month
        logger.info("Downloading %s to %s from Earth Engine, one year per request...", config.FIRST_MONTH, last_month)
        write_set(staging, monthly_table(fetch_monthly(GROUNDWATER, last_month), GROUNDWATER),
                  monthly_table(fetch_monthly(RAINFALL, last_month), RAINFALL), boundaries_geojson(fetch_boundaries()))
        check_set(staging, last_month)
        record = extraction_record(last_month, newest_daily_image, newest_pentad, compare_set(staging))
        show_result(record["comparison"])
        if check_only:
            logger.info("Check only: nothing was saved.")
            return record
        folder = save_update(staging, record)
    logger.info("Saved in %s. Running the pipeline...", folder)
    run_pipeline_process()
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download newer satellite months from Google Earth Engine as a "
                                                 "complete new copy, then run the pipeline.")
    parser.add_argument("--check", action="store_true",
                        help="download and compare only; save nothing")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    update(check_only=arguments.check)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

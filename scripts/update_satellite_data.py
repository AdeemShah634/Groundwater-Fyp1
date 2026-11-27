"""Download newer satellite months from Google Earth Engine as a complete new copy, then run the pipeline.

Run from the project root:
    python -m scripts.update_satellite_data           # save a newer copy if there is one, then run the pipeline
    python -m scripts.update_satellite_data --check   # download and compare only; only the update report changes

Once per computer: put the Google Cloud project registered for Earth Engine in .env as EE_PROJECT, then sign in with
.\\.venv\\Scripts\\earthengine.exe authenticate --auth_mode localhost (the sign-in key is kept outside the project).

The method copies earthengine/extract_balochistan_gee_v3_latest.js step for step. Every update downloads all months
again from FIRST_MONTH, so the months in use always come from one extraction, and the copy in use is never changed
(Part 7).
"""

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
# Where each measure comes from and what its columns are called, as in extract_balochistan_gee_v3_latest.js
SOURCES = {
    GROUNDWATER: {"collection": config.EE_GROUNDWATER_COLLECTION, "band": config.EE_GROUNDWATER_BAND,
                  "scale": config.EE_GROUNDWATER_SCALE_M, "value": "gws_mm", "count": "days_in_data",
                  "file": config.GROUNDWATER_CSV.name},
    RAINFALL: {"collection": config.EE_RAINFALL_COLLECTION, "band": config.EE_RAINFALL_BAND,
               "scale": config.EE_RAINFALL_SCALE_M, "value": "rain_mm", "count": "pentads_in_data",
               "file": config.RAINFALL_CSV.name},
}


class UpdateError(Exception):
    """The update cannot go on. Nothing in the project has been changed."""


# --- Asking Earth Engine. These need the internet and a sign-in, so the tests replace them. ---

def connect(project):
    """Take the Google Cloud project's name; open a session with Earth Engine, or stop saying what to do."""
    try:
        ee.Initialize(project=project)
    except Exception as error:  # The library raises several kinds; each means the same to the person running this
        raise UpdateError("Earth Engine refused the connection. Sign in once with: .\\.venv\\Scripts\\earthengine.exe "
                          "authenticate --auth_mode localhost, and check EE_PROJECT in .env. "
                          f"Earth Engine said: {error}") from error


def newest_dates():
    """Return the dates of the newest daily groundwater image and the newest rainfall pentad, as 'YYYY-MM-DD'."""
    def newest(kind):
        images = ee.ImageCollection(SOURCES[kind]["collection"])
        return ee.Date(images.aggregate_max("system:time_start")).format("YYYY-MM-dd")
    return ee.List([newest(GROUNDWATER), newest(RAINFALL)]).getInfo()


def districts_on_server():
    """Return the 35 districts as Earth Engine features, made as in extract_balochistan_gee_v3_latest.js."""
    raw = (ee.FeatureCollection(config.EE_DISTRICTS_COLLECTION)
           .filter(ee.Filter.eq("gaul0_name", config.EE_COUNTRY))
           .filter(ee.Filter.inList("gaul1_name", list(config.EE_PROVINCE_NAMES))))

    def one_district(name):
        # A district stored as several pieces becomes one feature
        parts = raw.filter(ee.Filter.eq("gaul2_name", name))
        return ee.Feature(parts.geometry().dissolve(ee.ErrorMargin(config.EE_DISSOLVE_ERROR_MARGIN_M)),
                          {"district": name, "gaul2_code": parts.first().get("gaul2_code")})

    return ee.FeatureCollection(raw.aggregate_array("gaul2_name").distinct().sort().map(one_district))


def monthly_on_server(kind, first_month, month_count, districts):
    """Take a measure, a first month and a number of months; return one feature per district and month.

    As in extract_balochistan_gee_v3_latest.js: groundwater is the mean of the month's daily images, rainfall the sum
    of its pentads, and each is then averaged over the whole district on the dataset's own pixel size. Nothing is
    computed until the answer is asked for.
    """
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
    """Take a measure and the newest month; download every month from FIRST_MONTH, one year per request and a few
    requests at a time. Returns one dict per district and month."""
    districts = districts_on_server()

    def download(chunk):
        first_month, month_count = chunk
        features = monthly_on_server(kind, first_month, month_count, districts).getInfo()["features"]
        return [feature["properties"] for feature in features]

    chunks = month_chunks(config.FIRST_MONTH, last_month, config.EE_MONTHS_PER_REQUEST)
    with ThreadPoolExecutor(max_workers=config.EE_REQUEST_WORKERS) as pool:
        return [row for rows in pool.map(download, chunks) for row in rows]


def fetch_boundaries():
    """Download the 35 district boundaries; return them as GeoJSON features."""
    return districts_on_server().getInfo()["features"]


# --- Working with the answers ---

def newest_complete_month(newest_daily_image, newest_pentad):
    """Take the dates of the newest daily groundwater image and the newest rainfall pentad (a 5-day total); return
    the newest month that both datasets cover completely, as 'YYYY-MM'."""
    daily = pd.Timestamp(newest_daily_image)
    groundwater_month = daily.to_period("M") - (0 if daily.is_month_end else 1)
    pentad = pd.Timestamp(newest_pentad)
    rainfall_month = pentad.to_period("M") - (0 if pentad.day >= config.LAST_PENTAD_START_DAY else 1)
    return str(min(groundwater_month, rainfall_month))


def month_chunks(first_month, last_month, size):
    """Take a month range and the months per request; return (first month, number of months) for each request."""
    months = pd.period_range(first_month, last_month, freq="M")
    return [(str(months[start]), len(months[start:start + size])) for start in range(0, len(months), size)]


def monthly_table(rows, kind):
    """Take downloaded rows; return a v3 table in CLAUDE.md's column order, sorted by district and month."""
    source = SOURCES[kind]
    columns = ["district", "gaul2_code", "month", source["value"], source["count"]]
    return pd.DataFrame(rows, columns=columns).sort_values(["district", "month"], ignore_index=True)


def boundaries_geojson(features):
    """Take downloaded district features; return a GeoJSON collection keeping only district, gaul2_code and shape.

    Stops if a district came back as anything but a polygon, which the later steps could not use.
    """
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
    """Write the three files of one extraction into a new folder, in the formats the cleaning step reads."""
    folder.mkdir(parents=True)
    groundwater.to_csv(folder / SOURCES[GROUNDWATER]["file"], index=False, lineterminator="\n")
    rainfall.to_csv(folder / SOURCES[RAINFALL]["file"], index=False, lineterminator="\n")
    (folder / config.DISTRICTS_GEOJSON.name).write_text(json.dumps(boundaries), encoding="utf-8", newline="\n")


def check_set(folder, last_month):
    """Take a folder holding one downloaded extraction and its newest month; stop unless the three files pass the
    cleaning step's checks as one v3 set and every month is whole."""
    groundwater = clean.load_monthly(folder / SOURCES[GROUNDWATER]["file"])
    rainfall = clean.load_monthly(folder / SOURCES[RAINFALL]["file"])
    versions = [clean.validate_monthly(groundwater, SOURCES[GROUNDWATER]["value"], SOURCES[GROUNDWATER]["count"],
                                       last_month),
                clean.validate_monthly(rainfall, SOURCES[RAINFALL]["value"], SOURCES[RAINFALL]["count"], last_month),
                clean.validate_boundaries(folder / config.DISTRICTS_GEOJSON.name)["version"]]
    if clean.check_same_version(versions) != "v3":
        raise UpdateError("the downloaded files are not v3 files")
    clean.check_usable(clean.build_combined(groundwater, rainfall))


def compare_monthly(new, current, value_column):
    """Take the new and the current table of one measure; return how much the months they share differ."""
    shared = new.merge(current, on=["district", "month"], suffixes=("_new", "_current"))
    difference = (shared[f"{value_column}_new"] - shared[f"{value_column}_current"]).abs()
    largest = shared.loc[difference.idxmax()] if len(shared) else None
    return {"shared_rows": len(shared), "new_rows": len(new) - len(shared),
            "largest_difference_mm": None if largest is None else float(difference.max()),
            "largest_difference_at": None if largest is None else f"{largest['district']} {largest['month']}",
            "rows_differing": int((difference > config.UPDATE_DIFFERENCE_MM).sum())}


def compare_boundaries(new_geojson, current_geojson):
    """Take the new and the current GeoJSON files; return the district whose shape changed most and by how much: the
    area inside one shape but not the other, as a percentage of the current area, on the longitude/latitude grid."""
    def shapes(path):
        return {feature["properties"]["district"]: shape(feature["geometry"])
                for feature in json.loads(Path(path).read_text(encoding="utf-8"))["features"]}

    new, current = shapes(new_geojson), shapes(current_geojson)
    changes = {name: new[name].symmetric_difference(current[name]).area / current[name].area * 100 for name in current}
    district = max(changes, key=changes.get)
    return {"largest_shape_change_percent": changes[district], "district": district}


def compare_set(folder):
    """Take a folder holding a downloaded extraction; return how it differs from the satellite files in use."""
    return {
        kind: compare_monthly(clean.load_monthly(folder / source["file"]), clean.load_monthly(current_file),
                              source["value"])
        for (kind, source), current_file in zip(SOURCES.items(), (config.GROUNDWATER_CSV, config.RAINFALL_CSV))
    } | {"boundaries": compare_boundaries(folder / config.DISTRICTS_GEOJSON.name, config.DISTRICTS_GEOJSON)}


def extraction_record(last_month, newest_daily_image, newest_pentad, comparison):
    """Return what is saved beside an update: when and how it was made, and how it compares with the copy in use."""
    return {
        "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "made_by": "scripts/update_satellite_data.py, with the method of earthengine/extract_balochistan_gee_v3_latest.js",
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


def difference_text(value):
    """Take a difference in mm (or None); return it for the report."""
    return "none shared" if value is None else f"{value:.6f}"


def build_report(record, outcome):
    """Take the extraction record and what was done with the download; return the update report as Markdown."""
    comparison = record["comparison"]
    rows = [f"| {kind.capitalize()} | {comparison[kind]['shared_rows']:,} | {comparison[kind]['new_rows']:,} | "
            f"{difference_text(comparison[kind]['largest_difference_mm'])} | "
            f"{comparison[kind]['largest_difference_at'] or '-'} | {comparison[kind]['rows_differing']:,} |"
            for kind in SOURCES]
    boundaries = comparison["boundaries"]
    return "\n".join([
        "# Part 07 — Latest satellite update",
        "",
        f"Generated by `python -m scripts.update_satellite_data` on {record['made_at']}. {outcome}",
        "",
        "## What Earth Engine holds",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Newest daily groundwater image | {record['newest_daily_groundwater_image']} |",
        f"| Newest rainfall pentad (5-day total) | {record['newest_rainfall_pentad']} |",
        f"| Newest month complete in both | {record['last_month']} |",
        f"| Satellite files in use | {record['compared_with']} |",
        "",
        "## The download compared with the files in use",
        "",
        f"| Measure | Rows in both | New rows | Largest difference (mm) | Where | Rows differing by more than "
        f"{config.UPDATE_DIFFERENCE_MM} mm |",
        "|---|---:|---:|---:|---|---:|",
        *rows,
        "",
        f"District shapes: the largest change is in {boundaries['district']}, where "
        f"{boundaries['largest_shape_change_percent']:.4f}% of its area lies inside one shape but not the other.",
        "",
        "## Method",
        "",
        f"- Groundwater: {record['groundwater']}.",
        f"- Rainfall: {record['rainfall']}.",
        f"- Districts: {record['districts']}, each joined into one shape.",
        f"- Each dataset is averaged on its own pixel size, as the v2 files were; a pixel only partly inside a "
        f"district counts by the share inside. Months {record['first_month']} to {record['last_month']}, made by "
        f"{record['made_by']}.",
        f"- Only whole months are downloaded: a month counts as whole when its last daily image and its pentad "
        f"starting on day {config.LAST_PENTAD_START_DAY} both exist.",
        "",
        "Data source: NASA GLDAS-2.2 GRACE-DA and CHIRPS, through Google Earth Engine; district boundaries FAO GAUL "
        "2024.",
        "",
    ])


def save_update(staging, record):
    """Copy a checked extraction into its own folder beside any earlier ones; return the new folder.

    Its fingerprints are written last, so a copy interrupted part-way can never pass the cleaning step's check.
    """
    target = config.SATELLITE_UPDATES_DIR / record["last_month"]
    if target.exists():
        raise UpdateError(f"{target} already exists, and a saved update is never changed")
    (staging / config.UPDATE_RECORD_NAME).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8",
                                                     newline="\n")
    shutil.copytree(staging, target)
    clean.ensure_checksums(target, target / config.CHECKSUMS_FILE.name)
    return target


def run_pipeline_process():
    """Run the pipeline in a new process. It reads core/config.py afresh, so it uses the newly saved copy."""
    subprocess.run([sys.executable, "-m", "scripts.run_pipeline"], check=True, cwd=config.PROJECT_ROOT)


def update(check_only=False):
    """Download the newest complete months, check them and compare them with the files in use, then write the update
    report. Unless check_only, save them as a new copy and run the pipeline on it.

    Returns the extraction record, or None if Earth Engine holds no newer complete month.
    """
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
        if check_only:
            outcome = ("Check only: the download was checked, compared with the files in use and deleted. Nothing else "
                       "in the project changed.")
        else:
            folder = save_update(staging, record).relative_to(config.PROJECT_ROOT).as_posix()
            outcome = (f"Saved as `{folder}/`, then the pipeline was started on it; the `pipeline_runs` table records "
                       "how that run ended.")
    config.UPDATE_REPORT.write_text(build_report(record, outcome), encoding="utf-8", newline="\n")
    logger.info("Wrote the report to %s", config.UPDATE_REPORT)
    if not check_only:
        run_pipeline_process()
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download newer satellite months from Google Earth Engine as a "
                                                 "complete new copy, then run the pipeline.")
    parser.add_argument("--check", action="store_true",
                        help="download and compare only; nothing in the project changes except the update report")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    update(check_only=arguments.check)
    logger.info("Finished in %.1f seconds", time.perf_counter() - started)

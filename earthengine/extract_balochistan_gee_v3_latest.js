// =====================================================================
// Groundwater Sustainability Monitoring & Forecasting System for Balochistan
// Google Earth Engine extraction script - v3 (latest months + GAUL codes)
// Paste into code.earthengine.google.com, press Run, then RUN the 3 tasks.
//
// Produces 3 files in Google Drive (folder FOLDER):
//   1. balochistan_groundwater_monthly.csv  - NASA GLDAS-2.2 CLSM GRACE-DA, groundwater storage (mm)
//   2. balochistan_rainfall_monthly.csv     - CHIRPS rainfall, monthly total (mm)
//   3. balochistan_districts.geojson        - district boundaries (FAO GAUL 2024, level 2) + gaul2_code
// One row per district per month. Expected: 35 districts.
//
// What changed from the old v3 script:
//   - Uses the SAME averaging squares as the verified v2 data
//     (27,830 m for groundwater, 5,566 m for rainfall), so old months
//     come out identical and only new months are added.
//   - The last month is found automatically: the latest month that is
//     COMPLETE in BOTH datasets (no half months).
// =====================================================================

// ----------------------------- SETTINGS -----------------------------
var START        = '2003-02-01';   // first month of GLDAS-2.2 GRACE-DA data (same as v2)
var END_OVERRIDE = null;           // leave null = automatic latest complete month.
                                   // To force an end, write e.g. '2026-09-01' (= up to Aug 2026).
var FOLDER       = 'FYP_Groundwater_v3_latest';  // Google Drive folder for the exports
var GW_SCALE     = 27830;          // metres - groundwater averaging square (same as v2)
var RAIN_SCALE   = 5566;           // metres - rainfall averaging square (same as v2)

// ----------------------------- 1. DISTRICTS -------------------------
var gaul = ee.FeatureCollection('projects/sat-io/open-datasets/FAO/GAUL/GAUL_2024_L2');

var raw = gaul
  .filter(ee.Filter.eq('gaul0_name', 'Pakistan'))
  .filter(ee.Filter.inList('gaul1_name', ['Balochistan', 'Baluchistan']));
print('GAUL pieces found for Balochistan:', raw.size());

// Merge any district stored as several pieces into one feature, keep its GAUL code.
var names = raw.aggregate_array('gaul2_name').distinct().sort();
var districts = ee.FeatureCollection(names.map(function (n) {
  var parts = raw.filter(ee.Filter.eq('gaul2_name', n));
  return ee.Feature(parts.geometry().dissolve(ee.ErrorMargin(10)), {
    district: n,
    gaul2_code: parts.first().get('gaul2_code')
  });
}));
print('Number of districts (must be 35):', districts.size());
print('District names + GAUL codes:', districts.reduceColumns(
  ee.Reducer.toList(2), ['district', 'gaul2_code']).get('list'));
Map.centerObject(districts, 6);
Map.addLayer(districts, {color: '1f77b4'}, 'Balochistan districts');

// ----------------------------- 2. DATASETS --------------------------
var gldas  = ee.ImageCollection('NASA/GLDAS/V022/CLSM/G025/DA1D').select('GWS_tavg');
var chirps = ee.ImageCollection('UCSB-CHG/CHIRPS/PENTAD').select('precipitation');

var lastG = ee.Date(gldas.aggregate_max('system:time_start'));
var lastC = ee.Date(chirps.aggregate_max('system:time_start'));
print('Last GLDAS day available:', lastG.format('YYYY-MM-dd'));
print('Last CHIRPS pentad starts:', lastC.format('YYYY-MM-dd'));

// ----------------------------- 3. AUTOMATIC END ---------------------
// GLDAS is daily: a month is complete if its last day is in the data.
var dayAfterG = lastG.advance(1, 'day');
var endG = ee.Date.fromYMD(dayAfterG.get('year'), dayAfterG.get('month'), 1);

// CHIRPS pentad 6 of a month starts on the 26th: if it is there, that month is complete.
var firstOfC = ee.Date.fromYMD(lastC.get('year'), lastC.get('month'), 1);
var endC = ee.Date(ee.Algorithms.If(lastC.get('day').gte(26),
                                    firstOfC.advance(1, 'month'), firstOfC));

// Use the earlier of the two, so both files cover exactly the same months.
var autoEnd = ee.Date(ee.Algorithms.If(endG.millis().lt(endC.millis()), endG, endC));
var end = END_OVERRIDE ? ee.Date(END_OVERRIDE) : autoEnd;

var start = ee.Date(START);
var nMonths = end.difference(start, 'month').round();
var months = ee.List.sequence(0, nMonths.subtract(1)).map(function (i) {
  return start.advance(i, 'month');
});
print('FIRST month exported:', start.format('YYYY-MM'));
print('LAST month exported (write this down):', end.advance(-1, 'month').format('YYYY-MM'));
print('Number of months:', nMonths);
print('Expected rows per CSV (35 x months):', nMonths.multiply(35));

// ----------------------------- 4. GROUNDWATER -----------------------
var groundwater = ee.FeatureCollection(months.map(function (d) {
  d = ee.Date(d);
  var monthImages = gldas.filterDate(d, d.advance(1, 'month'));
  var monthMean = monthImages.mean();           // daily values -> monthly mean (mm)
  var daysInData = monthImages.size();           // how many daily images went into the mean
  return monthMean.reduceRegions({
    collection: districts,
    reducer: ee.Reducer.mean(),                  // average over the whole district
    scale: GW_SCALE,
    tileScale: 4
  }).map(function (f) {
    return ee.Feature(null, {
      district: f.get('district'),
      gaul2_code: f.get('gaul2_code'),
      month: d.format('YYYY-MM'),
      gws_mm: f.get('mean'),
      days_in_data: daysInData
    });
  });
})).flatten();

// ----------------------------- 5. RAINFALL --------------------------
var rainfall = ee.FeatureCollection(months.map(function (d) {
  d = ee.Date(d);
  var monthImages = chirps.filterDate(d, d.advance(1, 'month'));
  var monthTotal = monthImages.sum();            // 6 pentads -> monthly total (mm)
  var pentads = monthImages.size();              // must be 6 for a complete month
  return monthTotal.reduceRegions({
    collection: districts,
    reducer: ee.Reducer.mean(),                  // district-average rainfall
    scale: RAIN_SCALE,
    tileScale: 4
  }).map(function (f) {
    return ee.Feature(null, {
      district: f.get('district'),
      gaul2_code: f.get('gaul2_code'),
      month: d.format('YYYY-MM'),
      rain_mm: f.get('mean'),
      pentads_in_data: pentads
    });
  });
})).flatten();

// Quick look before exporting (first rows)
print('Groundwater sample:', groundwater.limit(5));
print('Rainfall sample:', rainfall.limit(5));

// ----------------------------- 6. EXPORTS ---------------------------
// After pressing Run, open the "Tasks" tab (top right) and click RUN on each of the 3 tasks.
Export.table.toDrive({
  collection: groundwater,
  description: 'balochistan_groundwater_monthly',
  folder: FOLDER,
  fileFormat: 'CSV',
  selectors: ['district', 'gaul2_code', 'month', 'gws_mm', 'days_in_data']
});

Export.table.toDrive({
  collection: rainfall,
  description: 'balochistan_rainfall_monthly',
  folder: FOLDER,
  fileFormat: 'CSV',
  selectors: ['district', 'gaul2_code', 'month', 'rain_mm', 'pentads_in_data']
});

Export.table.toDrive({
  collection: districts,
  description: 'balochistan_districts',
  folder: FOLDER,
  fileFormat: 'GeoJSON'
});
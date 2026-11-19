// =====================================================================
// Groundwater Sustainability Monitoring & Forecasting System for Balochistan
// Google Earth Engine extraction script (paste into code.earthengine.google.com)
//
// Produces 3 files in Google Drive (folder FOLDER):
//   1. balochistan_groundwater_monthly.csv  - NASA GLDAS-2.2 CLSM GRACE-DA, groundwater storage (mm)
//   2. balochistan_rainfall_monthly.csv     - CHIRPS rainfall, monthly total (mm)
//   3. balochistan_districts.geojson        - district boundaries (FAO GAUL 2024, level 2)
// One row per district per month. Expected: 35 districts.
// =====================================================================

// ----------------------------- SETTINGS -----------------------------
var START  = '2003-02-01';  // first month of GLDAS-2.2 GRACE-DA data
var END    = '2026-06-01';  // first day AFTER the last month you want (this gives up to May 2026).
                            // Check "Last GLDAS day available" in the Console and only include
                            // months that are complete.
var FOLDER = 'FYP_Groundwater_v3';  // Google Drive folder for the exports
// Each dataset is averaged on its own pixel size (GLDAS 0.25 degree, CHIRPS 0.05 degree), as the verified v2
// files were: these two numbers reproduce the v2 values exactly (found in Part 7). A pixel only partly inside a
// district counts by the share inside, so small districts are never empty. Keep them equal to core/config.py.
var GW_SCALE   = 27830;             // metres, groundwater (GLDAS)
var RAIN_SCALE = 5566;              // metres, rainfall (CHIRPS)

// ----------------------------- 1. DISTRICTS -------------------------
var gaul = ee.FeatureCollection('projects/sat-io/open-datasets/FAO/GAUL/GAUL_2024_L2');
print('GAUL field names (district name field should be gaul2_name):', gaul.first().propertyNames());

var raw = gaul
  .filter(ee.Filter.eq('gaul0_name', 'Pakistan'))
  .filter(ee.Filter.inList('gaul1_name', ['Balochistan', 'Baluchistan']));
print('GAUL features found for Balochistan:', raw.size());

// Merge any district that is stored as several pieces into one feature.
var names = raw.aggregate_array('gaul2_name').distinct().sort();
var districts = ee.FeatureCollection(names.map(function (n) {
  var parts = raw.filter(ee.Filter.eq('gaul2_name', n));
  return ee.Feature(parts.geometry().dissolve(ee.ErrorMargin(10)), {
    district: n,
    gaul2_code: parts.first().get('gaul2_code')
  });
}));
print('Number of districts (expected 35):', districts.size());
print('District names:', districts.aggregate_array('district'));
Map.centerObject(districts, 6);
Map.addLayer(districts, {color: '1f77b4'}, 'Balochistan districts');

// ----------------------------- 2. MONTH LIST ------------------------
var start = ee.Date(START);
var end = ee.Date(END);
var nMonths = end.difference(start, 'month').round();
var months = ee.List.sequence(0, nMonths.subtract(1)).map(function (i) {
  return start.advance(i, 'month');
});
print('Number of months:', nMonths);

// ----------------------------- 3. GROUNDWATER -----------------------
var gldas = ee.ImageCollection('NASA/GLDAS/V022/CLSM/G025/DA1D').select('GWS_tavg');
print('Last GLDAS day available:', ee.Date(gldas.aggregate_max('system:time_start')).format('YYYY-MM-dd'));

var groundwater = ee.FeatureCollection(months.map(function (d) {
  d = ee.Date(d);
  var monthImages = gldas.filterDate(d, d.advance(1, 'month'));
  var monthMean = monthImages.mean();          // daily values -> monthly mean (mm)
  var daysInData = monthImages.size();          // how many daily images went into the mean
  return monthMean.reduceRegions({
    collection: districts,
    reducer: ee.Reducer.mean(),                 // average over the whole district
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

// ----------------------------- 4. RAINFALL --------------------------
var chirps = ee.ImageCollection('UCSB-CHG/CHIRPS/PENTAD').select('precipitation');
print('Last CHIRPS pentad available:', ee.Date(chirps.aggregate_max('system:time_start')).format('YYYY-MM-dd'));

var rainfall = ee.FeatureCollection(months.map(function (d) {
  d = ee.Date(d);
  var monthImages = chirps.filterDate(d, d.advance(1, 'month'));
  var monthTotal = monthImages.sum();           // 6 pentads -> monthly total (mm)
  var pentads = monthImages.size();             // should be 6 for a complete month
  return monthTotal.reduceRegions({
    collection: districts,
    reducer: ee.Reducer.mean(),                 // district-average rainfall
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

// ----------------------------- 5. EXPORTS ---------------------------
// After running, open the "Tasks" tab (top right) and click RUN on each of the 3 tasks.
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

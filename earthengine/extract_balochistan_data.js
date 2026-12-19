// Monthly groundwater storage and rainfall for the 35 mapped districts of Balochistan, from Google Earth Engine.
//
// For every month from START to the newest month that is complete in both datasets, it makes:
// - balochistan_groundwater_monthly.csv: NASA GLDAS-2.2 CLSM GRACE-DA (NASA/GLDAS/V022/CLSM/G025/DA1D, band
//   GWS_tavg), the mean of the month's daily images, averaged over each district at GW_SCALE metres.
//   days_in_data counts the daily images.
// - balochistan_rainfall_monthly.csv: CHIRPS (UCSB-CHG/CHIRPS/PENTAD, band precipitation), the month's 5-day totals
//   added up and averaged over each district at RAIN_SCALE metres. pentads_in_data counts the 5-day totals.
// - balochistan_districts.geojson: the district shapes from FAO GAUL 2024, level 2
//   (projects/sat-io/open-datasets/FAO/GAUL/GAUL_2024_L2), Pakistan, Balochistan; each district's pieces are joined
//   into one shape.
// Every CSV row carries the district name, its GAUL code and the month.
//
// How to run: open the Earth Engine Code Editor (https://code.earthengine.google.com), paste this script and press
// Run. The Console shows the last month exported and the number of rows to expect (35 x months). Then start the
// three exports in the Tasks tab: they save the files to the Google Drive folder named in FOLDER. To stop at an
// earlier month, set END_OVERRIDE to the first day of the month after it, for example '2026-10-01'.
//
// scripts/update_satellite_data.py downloads the same data with the same method directly from Python.

var START        = '2003-02-01';
var END_OVERRIDE = null;
var FOLDER       = 'FYP_Groundwater_v3_latest';
var GW_SCALE     = 27830;
var RAIN_SCALE   = 5566;

var gaul = ee.FeatureCollection('projects/sat-io/open-datasets/FAO/GAUL/GAUL_2024_L2');

var raw = gaul
  .filter(ee.Filter.eq('gaul0_name', 'Pakistan'))
  .filter(ee.Filter.inList('gaul1_name', ['Balochistan', 'Baluchistan']));
print('GAUL pieces found for Balochistan:', raw.size());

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

var gldas  = ee.ImageCollection('NASA/GLDAS/V022/CLSM/G025/DA1D').select('GWS_tavg');
var chirps = ee.ImageCollection('UCSB-CHG/CHIRPS/PENTAD').select('precipitation');

var lastG = ee.Date(gldas.aggregate_max('system:time_start'));
var lastC = ee.Date(chirps.aggregate_max('system:time_start'));
print('Last GLDAS day available:', lastG.format('YYYY-MM-dd'));
print('Last CHIRPS pentad starts:', lastC.format('YYYY-MM-dd'));

var dayAfterG = lastG.advance(1, 'day');
var endG = ee.Date.fromYMD(dayAfterG.get('year'), dayAfterG.get('month'), 1);

var firstOfC = ee.Date.fromYMD(lastC.get('year'), lastC.get('month'), 1);
var endC = ee.Date(ee.Algorithms.If(lastC.get('day').gte(26),
                                    firstOfC.advance(1, 'month'), firstOfC));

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

var groundwater = ee.FeatureCollection(months.map(function (d) {
  d = ee.Date(d);
  var monthImages = gldas.filterDate(d, d.advance(1, 'month'));
  var monthMean = monthImages.mean();
  var daysInData = monthImages.size();
  return monthMean.reduceRegions({
    collection: districts,
    reducer: ee.Reducer.mean(),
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

var rainfall = ee.FeatureCollection(months.map(function (d) {
  d = ee.Date(d);
  var monthImages = chirps.filterDate(d, d.advance(1, 'month'));
  var monthTotal = monthImages.sum();
  var pentads = monthImages.size();
  return monthTotal.reduceRegions({
    collection: districts,
    reducer: ee.Reducer.mean(),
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

print('Groundwater sample:', groundwater.limit(5));
print('Rainfall sample:', rainfall.limit(5));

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
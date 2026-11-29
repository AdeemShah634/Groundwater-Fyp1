// Settings of the website itself, defined once. The colours, labels and notes of the results are not here: they come
// from the API (CLAUDE.md section 5, rule 5), so the website never hard-codes them.

export const YEAR_TICK_STEP = 4; // Graphs of the whole record label every 4th year
// The 5-year forecast graph covers fewer years than the whole record, so it labels every 2nd year
export const TRACK_RECORD_YEAR_TICK_STEP = 2;
// The 5-year forecast graph on the model comparison page starts this many real months before the forecast
export const FORECAST_CONTEXT_MONTHS = 120;

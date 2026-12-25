// Turns numbers and months into the text shown on the pages.

const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const FULL_MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];

export function monthLabel(month) {
  const [year, number] = month.split("-");
  return `${MONTH_NAMES[Number(number) - 1]} ${year}`;
}

export function monthName(month) {
  const [year, number] = month.split("-");
  return `${FULL_MONTH_NAMES[Number(number) - 1]} ${year}`;
}

export function count(value) {
  return value.toLocaleString("en-GB");
}

export function mm(value, digits = 1) {
  return value == null ? "–" : `${value.toFixed(digits)} mm`;
}

export function signed(value, digits = 2) {
  if (value == null) return "–";
  const text = Math.abs(value).toFixed(digits);
  if (Number(text) === 0) return text;
  return value < 0 ? `−${text}` : `+${text}`;
}

export function trendWord(row) {
  const slope = row.trend.sen_slope_mm_per_year;
  if (Number(Math.abs(slope).toFixed(2)) === 0) return "Neutral";
  return slope < 0 ? "Falling" : "Rising";
}

export function bandName(meta) {
  return `${Math.round(meta.interval_width * 100)}% range`;
}

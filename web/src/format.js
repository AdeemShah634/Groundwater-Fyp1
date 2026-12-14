const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const FULL_MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];
const TREND_WORDS = { decreasing: "Falling", increasing: "Rising", "no trend": "No clear trend" };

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

export function dateLabel(isoText) {
  return new Date(isoText).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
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
  return TREND_WORDS[row.trend.trend];
}

export function bandName(meta) {
  return `${Math.round(meta.interval_width * 100)}% range`;
}

// How numbers, months and dates are written on screen.

const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const FULL_MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];

/** Take a month 'YYYY-MM'; return it as 'May 2026'. */
export function monthLabel(month) {
  const [year, number] = month.split("-");
  return `${MONTH_NAMES[Number(number) - 1]} ${year}`;
}

/** Take a month 'YYYY-MM'; return it in full, as 'September 2026'. */
export function monthName(month) {
  const [year, number] = month.split("-");
  return `${FULL_MONTH_NAMES[Number(number) - 1]} ${year}`;
}

/** Take a whole number; return it with thousands separators, as '2,595,492'. */
export function count(value) {
  return value.toLocaleString("en-GB");
}

/** Take a date-time from the API; return the day as '20 Nov 2026'. */
export function dateLabel(isoText) {
  return new Date(isoText).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** Take a value in mm; return it with its unit, or a dash if there is none. */
export function mm(value, digits = 1) {
  return value == null ? "–" : `${value.toFixed(digits)} mm`;
}

/** Take a number; return it with its sign written out (a true minus sign, so it cannot be misread as a dash). */
export function signed(value, digits = 2) {
  if (value == null) return "–";
  const text = Math.abs(value).toFixed(digits);
  if (Number(text) === 0) return text;
  return value < 0 ? `−${text}` : `+${text}`;
}

/** Take the API's meta; return the name of a forecast's band, such as '80% range'. */
export function bandName(meta) {
  return `${Math.round(meta.interval_width * 100)}% range`;
}

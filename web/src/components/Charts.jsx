// The dashboard's graphs (Chart.js). Every graph has a title, axis titles with units and a source line (CLAUDE.md
// section 11). Colours of the results come from the API; the graphs' own colours come from the page's style.
import { useMemo, useState } from "react";
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
} from "chart.js";
import { Bar, Line } from "react-chartjs-2";
import { bandName, mm, monthLabel, signed } from "../format.js";
import { TRACK_RECORD_CONTEXT_MONTHS, TRACK_RECORD_YEAR_TICK_STEP, YEAR_TICK_STEP } from "../settings.js";

// The API names each model's marker as the static charts do; these are the same shapes in Chart.js
const POINT_STYLES = { o: "circle", s: "rect", "^": "triangle", D: "rectRot", X: "crossRot", "*": "star", P: "cross",
  v: "triangle" };
// Chart.js has no downward triangle: the upward one is turned round for "v"
const POINT_ROTATION = { v: 180 };

// The graphs' own colours and font, read once from the style sheet (styles.css), which is in place before this file
// loads: the graphs are fetched only when a page with graphs is opened
const pageStyle = getComputedStyle(document.documentElement);
const token = (name) => pageStyle.getPropertyValue(name).trim();

ChartJS.register(BarElement, CategoryScale, Filler, Legend, LinearScale, LineElement, PointElement, Tooltip);
ChartJS.defaults.font.family = token("--font");
ChartJS.defaults.color = token("--chart-text");
ChartJS.defaults.animation = false; // A graph redraws at once when another district or cut-off is chosen

const TEXT_COLOUR = token("--chart-text");
const INK_COLOUR = token("--ink");
const REAL_COLOUR = token("--chart-real");
const RAIN_COLOUR = token("--chart-rain");
const GRID_COLOUR = token("--chart-grid");
const MUTED_COLOUR = token("--chart-muted");
const TREND_COLOUR = token("--chart-trend");
const SHADE_GAP = token("--chart-shade-gap");
const SHADE_FORECAST = token("--chart-shade-forecast");

/** Take a colour '#RRGGBB' and an opacity; return the colour as 'rgba(...)'. */
function faint(hex, opacity) {
  const [red, green, blue] = [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));
  return `rgba(${red}, ${green}, ${blue}, ${opacity})`;
}

const empty = (count) => Array(count).fill(null);

// Shades stretches of months behind the lines (the GRACE gap, the forecast) and marks a past forecast's cut-off
const monthMarks = {
  id: "monthMarks",
  beforeDatasetsDraw(chart, _args, options) {
    const { ctx, chartArea, scales } = chart;
    const half = (scales.x.getPixelForValue(1) - scales.x.getPixelForValue(0)) / 2;
    for (const stretch of options.stretches ?? []) {
      const left = scales.x.getPixelForValue(stretch.from) - half;
      const right = scales.x.getPixelForValue(stretch.to) + half;
      ctx.save();
      ctx.fillStyle = stretch.colour;
      ctx.fillRect(left, chartArea.top, right - left, chartArea.height);
      if (stretch.label) {
        ctx.fillStyle = TEXT_COLOUR;
        ctx.font = `11px ${ChartJS.defaults.font.family}`;
        ctx.fillText(stretch.label, left + 4, chartArea.top + 12);
      }
      ctx.restore();
    }
  },
  afterDatasetsDraw(chart, _args, options) {
    if (options.selected == null) return;
    const { ctx, chartArea, scales } = chart;
    const x = scales.x.getPixelForValue(options.selected);
    ctx.save();
    ctx.strokeStyle = INK_COLOUR;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(x, chartArea.top);
    ctx.lineTo(x, chartArea.bottom);
    ctx.stroke();
    ctx.restore();
  },
};

/** Take the months on the x axis; return tick settings that label every few Januaries with the year. */
function yearTicks(labels, step = YEAR_TICK_STEP) {
  return {
    autoSkip: false,
    maxRotation: 0,
    callback: (_value, index) => {
      const month = labels[index];
      const year = Number(month.slice(0, 4));
      return month.endsWith("-01") && year % step === 0 ? String(year) : null;
    },
  };
}

/** Take a district's real months (lists in month order) and a number of months, or none; return only that many of
 * the newest months, or all of them. */
function newestMonths(monthly, count) {
  if (!count || count >= monthly.months.length) return monthly;
  const start = monthly.months.length - count;
  return Object.fromEntries(
    Object.entries(monthly).map(([key, value]) => [key, Array.isArray(value) ? value.slice(start) : value]),
  );
}

/** The real record and the forecast with its band. With contextMonths, only that many of the newest real months are
 * drawn before the forecast, so the 5 forecast years are wide enough to read (model comparison page). */
export function GroundwaterChart({ name, monthly: record, forecast, model, meta, contextMonths }) {
  const monthly = useMemo(() => newestMonths(record, contextMonths), [record, contextMonths]);
  const tickStep = contextMonths ? TRACK_RECORD_YEAR_TICK_STEP : YEAR_TICK_STEP;
  const realCount = monthly.months.length;
  const labels = useMemo(() => [...monthly.months, ...forecast.months], [monthly, forecast]);

  const band = bandName(meta);
  const chartData = useMemo(() => {
    const bandColour = faint(model.colour, meta.band_opacity);
    const forecastCount = forecast.months.length;
    return {
      labels,
      datasets: [
        {
          label: "Real (stored water)",
          data: [...monthly.gws_mm, ...empty(forecastCount)],
          borderColor: REAL_COLOUR,
          backgroundColor: REAL_COLOUR,
          borderWidth: 1.5,
          pointStyle: "triangle",
          rotation: 180,
          pointRadius: (context) => (monthly.on_floor[context.dataIndex] ? 3 : 0),
          pointHoverRadius: 4,
        },
        {
          label: band,
          data: [...empty(realCount), ...forecast.upper_mm],
          backgroundColor: bandColour,
          borderWidth: 0,
          pointRadius: 0,
          pointHoverRadius: 0,
          fill: false,
        },
        {
          label: `${band}, lower edge`,
          hideInLegend: true,
          data: [...empty(realCount), ...forecast.lower_mm],
          backgroundColor: bandColour,
          borderWidth: 0,
          pointRadius: 0,
          pointHoverRadius: 0,
          fill: "-1", // Fills up to the upper edge: the band
        },
        {
          label: `Forecast: ${model.label} (most likely path)`,
          // Starts at the newest real value, so the dashed line carries on from the real one
          data: [...empty(realCount - 1), monthly.gws_mm[realCount - 1], ...forecast.yhat_mm],
          borderColor: model.colour,
          backgroundColor: model.colour,
          borderWidth: 1.8,
          borderDash: [6, 4],
          pointStyle: "triangle",
          rotation: 180,
          pointRadius: (context) => (forecast.on_floor[context.dataIndex - realCount] ? 3 : 0),
          pointHoverRadius: 4,
        },
      ],
    };
  }, [labels, monthly, forecast, model, meta.band_opacity, realCount, band]);

  const options = useMemo(() => {
    const gapFrom = labels.indexOf(meta.grace_gap[0]);
    const gapTo = labels.indexOf(meta.grace_gap[1]);
    const stretches = [{ from: realCount, to: labels.length - 1, colour: SHADE_FORECAST, label: "Forecast" }];
    if (gapFrom >= 0 && gapTo >= 0) stretches.unshift({ from: gapFrom, to: gapTo, colour: SHADE_GAP });
    return {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { ticks: yearTicks(labels, tickStep), grid: { display: false } },
        y: { title: { display: true, text: "Stored water (mm)" }, grid: { color: GRID_COLOUR } },
      },
      plugins: {
        legend: {
          onClick: null, // Hiding one edge of the band would leave a broken shape
          labels: {
            boxWidth: 14,
            boxHeight: 8,
            filter: (item, data) => !data.datasets[item.datasetIndex].hideInLegend,
          },
        },
        tooltip: {
          filter: (item) => item.raw != null && item.datasetIndex !== 2 && !(item.datasetIndex === 3 && item.dataIndex < realCount),
          callbacks: {
            title: (items) => monthLabel(labels[items[0].dataIndex]),
            label: (item) => {
              if (item.datasetIndex === 1) {
                const position = item.dataIndex - realCount;
                return `${band}: ${forecast.lower_mm[position].toFixed(1)} to ${forecast.upper_mm[position].toFixed(1)} mm`;
              }
              return `${item.dataset.label}: ${item.raw.toFixed(1)} mm`;
            },
            afterBody: (items) => {
              const index = items[0].dataIndex;
              const lines = [];
              if (index < realCount) {
                if (monthly.on_floor[index]) lines.push("▼ On the floor");
                if (monthly.grace_gap[index]) lines.push("Between the GRACE missions");
              } else {
                const position = index - realCount;
                if (forecast.on_floor[position]) lines.push("▼ On the floor");
                if (forecast.below_floor[position]) lines.push("Under the lowest real value: flagged, never changed");
              }
              return lines;
            },
          },
        },
        monthMarks: { stretches },
      },
    };
  }, [labels, meta.grace_gap, realCount, forecast, monthly, band, tickStep]);

  return (
    <figure className="chart">
      <figcaption className="chart-title">Groundwater storage: real record and forecast ({model.label})</figcaption>
      <div className="chart-box chart-box-tall">
        <Line
          data={chartData}
          options={options}
          plugins={[monthMarks]}
          role="img"
          aria-label={`Line graph of ${name}'s monthly groundwater storage in mm, real from ${monthLabel(monthly.months[0])} to ${monthLabel(monthly.months[realCount - 1])}, then the forecast (${model.label}) with its ${band} to ${monthLabel(labels[labels.length - 1])}.`}
        />
      </div>
      <p className="chart-source">
        ▼ a month on the floor. Grey: between the GRACE missions. {meta.source_line}.
      </p>
    </figure>
  );
}

/** A district's real record with its trend line (Sen's slope) and its floor (the lowest real value), for the Dataset
 * Explorer. Takes the district's months (/api/districts/{id}/monthly) and its row of /api/dataset. */
export function RecordChart({ name, monthly, row, meta }) {
  const labels = monthly.months;
  const last = labels.length - 1;
  const { trend } = row;
  const trendLabel = `Trend (Sen's slope): ${signed(trend.sen_slope_mm_per_year)} mm/year, ${
    trend.significant ? "significant" : "not significant"
  }`;
  const floorLabel = `Floor: lowest real value, ${mm(row.floor_mm)}`;

  const chartData = useMemo(
    () => ({
      labels,
      datasets: [
        {
          label: "Real (stored water)",
          data: monthly.gws_mm,
          borderColor: REAL_COLOUR,
          backgroundColor: REAL_COLOUR,
          borderWidth: 1.5,
          pointStyle: "triangle",
          rotation: 180,
          pointRadius: (context) => (monthly.on_floor[context.dataIndex] ? 3 : 0),
          pointHoverRadius: 4,
        },
        {
          label: trendLabel,
          // A straight line: its two ends only, joined across the months between them
          data: labels.map((_, index) => (index === 0 ? trend.line_start_mm : index === last ? trend.line_end_mm : null)),
          spanGaps: true,
          borderColor: TREND_COLOUR,
          backgroundColor: TREND_COLOUR,
          borderWidth: 2.2,
          pointRadius: 0,
          pointHoverRadius: 0,
        },
        {
          label: floorLabel,
          data: labels.map(() => row.floor_mm),
          borderColor: INK_COLOUR,
          backgroundColor: INK_COLOUR,
          borderWidth: 1.2,
          borderDash: [2, 3],
          pointRadius: 0,
          pointHoverRadius: 0,
        },
      ],
    }),
    [labels, monthly, trend, row.floor_mm, last, trendLabel, floorLabel],
  );

  const options = useMemo(() => {
    const gapFrom = labels.indexOf(meta.grace_gap[0]);
    const gapTo = labels.indexOf(meta.grace_gap[1]);
    return {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { ticks: yearTicks(labels), grid: { display: false } },
        y: { title: { display: true, text: "Stored water (mm)" }, grid: { color: GRID_COLOUR } },
      },
      plugins: {
        legend: { onClick: null, labels: { boxWidth: 14, boxHeight: 8 } },
        tooltip: {
          filter: (item) => item.datasetIndex === 0, // The two straight lines are named in the legend
          callbacks: {
            title: (items) => monthLabel(labels[items[0].dataIndex]),
            label: (item) => `${item.dataset.label}: ${item.raw.toFixed(1)} mm`,
            afterBody: (items) => {
              const index = items[0].dataIndex;
              const lines = [];
              if (monthly.on_floor[index]) lines.push("▼ On the floor");
              if (monthly.grace_gap[index]) lines.push("Between the GRACE missions");
              return lines;
            },
          },
        },
        monthMarks: {
          stretches: gapFrom >= 0 && gapTo >= 0 ? [{ from: gapFrom, to: gapTo, colour: SHADE_GAP }] : [],
        },
      },
    };
  }, [labels, meta.grace_gap, monthly]);

  return (
    <figure className="chart">
      <figcaption className="chart-title">Groundwater storage, {monthLabel(labels[0])} to {monthLabel(labels[last])}</figcaption>
      <div className="chart-box chart-box-tall">
        <Line
          data={chartData}
          options={options}
          plugins={[monthMarks]}
          role="img"
          aria-label={`Line graph of ${name}'s monthly groundwater storage in mm, ${monthLabel(labels[0])} to ${monthLabel(labels[last])}, with its trend line (${signed(trend.sen_slope_mm_per_year)} mm per year) and its lowest real value (${mm(row.floor_mm)}) as a dotted line.`}
        />
      </div>
      <p className="chart-source">
        ▼ a month on the floor. Grey: between the GRACE missions. {meta.source_line}.
      </p>
    </figure>
  );
}

// How the forecasts of models other than the model shown are drawn beside it: dotted, without their band
const OTHER_MODEL_DASH = [2, 3];

/** The forecasts two models made at one past cut-off, beside what really happened (model comparison page). Takes
 * the district's real months and one track record per model, in the order of models; the API sends the cut-offs to
 * offer (every second reporting cut-off). */
export function PastForecastsChart({ name, monthly, records, models, meta }) {
  const shownAt = Math.max(0, models.findIndex((model) => model.is_model_shown));
  const shown = models[shownAt];
  const offered = records[shownAt].cutoffs.map((cutoff) => cutoff.origin);
  const [origin, setOrigin] = useState(offered[0]);
  const band = bandName(meta);
  const madeIn = monthLabel(origin);
  const forecasts = records.map((record) => record.cutoffs.find((cutoff) => cutoff.origin === origin));
  const shownForecast = forecasts[shownAt];
  // The same stretch of months for every cut-off, so the graph does not jump when another one is chosen
  const start = Math.max(0, monthly.months.indexOf(offered[0]) - TRACK_RECORD_CONTEXT_MONTHS);
  const labels = useMemo(() => monthly.months.slice(start), [monthly, start]);
  const cutoffIndex = labels.indexOf(origin);
  const first = cutoffIndex + 1; // The first month forecast

  const chartData = useMemo(() => {
    const place = (values) => [...empty(first), ...values, ...empty(labels.length - first - values.length)];
    const bandColour = faint(shown.colour, meta.band_opacity);
    const lines = models.map((model, position) => ({
      label: `${model.label}, forecast made in ${madeIn}`,
      data: place(forecasts[position].predicted_mm),
      borderColor: model.colour,
      backgroundColor: model.colour,
      borderWidth: position === shownAt ? 2 : 1.8,
      borderDash: position === shownAt ? [6, 4] : OTHER_MODEL_DASH,
      pointRadius: 0,
      pointHoverRadius: 4,
    }));
    return {
      labels,
      datasets: [
        {
          label: "Real (stored water)",
          data: monthly.gws_mm.slice(start),
          borderColor: REAL_COLOUR,
          backgroundColor: REAL_COLOUR,
          borderWidth: 1.6,
          pointRadius: 0,
          pointHoverRadius: 4,
        },
        {
          label: `${shown.label} ${band}`,
          data: place(shownForecast.upper_mm),
          backgroundColor: bandColour,
          borderWidth: 0,
          pointRadius: 0,
          pointHoverRadius: 0,
          fill: false,
        },
        {
          label: `${band}, lower edge`,
          hideInLegend: true,
          data: place(shownForecast.lower_mm),
          backgroundColor: bandColour,
          borderWidth: 0,
          pointRadius: 0,
          pointHoverRadius: 0,
          fill: "-1", // Fills up to the upper edge: the band
        },
        ...lines,
      ],
    };
  }, [labels, monthly, start, first, models, forecasts, shown, shownAt, shownForecast, meta.band_opacity, band, madeIn]);

  const options = useMemo(
    () => ({
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { ticks: yearTicks(labels, TRACK_RECORD_YEAR_TICK_STEP), grid: { display: false } },
        y: { title: { display: true, text: "Stored water (mm)" }, grid: { color: GRID_COLOUR } },
      },
      plugins: {
        legend: {
          onClick: null, // Hiding one edge of the band would leave a broken shape
          labels: {
            boxWidth: 14,
            boxHeight: 8,
            filter: (item, data) => !data.datasets[item.datasetIndex].hideInLegend,
          },
        },
        tooltip: {
          filter: (item) => item.raw != null && item.datasetIndex !== 2,
          callbacks: {
            title: (items) => monthLabel(labels[items[0].dataIndex]),
            label: (item) => {
              if (item.datasetIndex === 1) {
                const position = item.dataIndex - first;
                return `${shown.label} ${band}: ${shownForecast.lower_mm[position].toFixed(1)} to ${shownForecast.upper_mm[position].toFixed(1)} mm`;
              }
              return `${item.dataset.label}: ${item.raw.toFixed(1)} mm`;
            },
          },
        },
        monthMarks: {
          stretches: [
            { from: first, to: first + shownForecast.months.length - 1, colour: SHADE_FORECAST, label: `Forecast from ${madeIn}` },
          ],
          selected: cutoffIndex,
        },
      },
    }),
    [labels, first, cutoffIndex, shown, shownForecast, band, madeIn],
  );

  const misses = models.map(
    (model, position) => `${model.label}${position === 0 ? " missed" : ""} by ${mm(forecasts[position].rmse_mm)}`,
  );
  return (
    <figure className="chart">
      <div className="district-tools">
        <div className="tabs tabs-small" role="group" aria-label="When the past forecasts were made">
          {offered.map((month) => (
            <button
              key={month}
              type="button"
              className={month === origin ? "tab tab-active" : "tab"}
              aria-pressed={month === origin}
              onClick={() => setOrigin(month)}
            >
              {monthLabel(month)}
            </button>
          ))}
        </div>
      </div>
      <figcaption className="chart-title">
        {name}: forecasts made in {madeIn} against what really happened
      </figcaption>
      <div className="chart-box chart-box-tall">
        <Line
          data={chartData}
          options={options}
          plugins={[monthMarks]}
          role="img"
          aria-label={`Line graph of ${name}'s real groundwater storage in mm, with the forecasts of ${models.map((model) => model.label).join(" and ")} made in ${madeIn} from the months up to then only, and the ${band} of ${shown.label}.`}
        />
      </div>
      <p className="chart-source">
        Each forecast saw only the months up to {madeIn}. Solid: what really happened. {meta.source_line}.
      </p>
      <p className="chart-note">
        In a typical month of these {shownForecast.months.length} (RMSE), {misses.join(" and ")}
        {shownForecast.coverage_pct == null
          ? "."
          : `; the real value was inside ${shown.label}'s ${band} in ${shownForecast.coverage_pct.toFixed(0)}% of months.`}
      </p>
    </figure>
  );
}

export function RainfallChart({ name, monthly, meta }) {
  const labels = monthly.months;
  const chartData = useMemo(
    () => ({
      labels,
      datasets: [
        {
          label: "Rainfall",
          data: monthly.rain_mm,
          backgroundColor: RAIN_COLOUR,
          barPercentage: 1,
          categoryPercentage: 1,
        },
      ],
    }),
    [labels, monthly],
  );
  const options = useMemo(
    () => ({
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { ticks: yearTicks(labels), grid: { display: false } },
        y: { title: { display: true, text: "Rainfall (mm per month)" }, grid: { color: GRID_COLOUR }, beginAtZero: true },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: (items) => monthLabel(labels[items[0].dataIndex]),
            label: (item) => `Rainfall: ${item.raw.toFixed(1)} mm`,
          },
        },
      },
    }),
    [labels],
  );
  return (
    <figure className="chart">
      <figcaption className="chart-title">Monthly rainfall</figcaption>
      <div className="chart-box">
        <Bar
          data={chartData}
          options={options}
          role="img"
          aria-label={`Bar graph of ${name}'s monthly rainfall in mm, ${monthLabel(labels[0])} to ${monthLabel(labels[labels.length - 1])}.`}
        />
      </div>
      <p className="chart-source">{meta.source_line}.</p>
    </figure>
  );
}

/** Take the comparison's yearly rows, a model, a year and a measure; return that model's value in that year. */
function yearValue(rows, model, year, measure) {
  return rows.find((row) => row.model === model && row.horizon_year === year)[measure];
}

const yearsOf = (comparison) => [...new Set(comparison.by_horizon_year.map((row) => row.horizon_year))];

export function ErrorByYearChart({ comparison, models }) {
  const chartData = useMemo(() => {
    const years = yearsOf(comparison);
    return {
      labels: years.map((year) => `Year ${year}`),
      datasets: models.map((model) => ({
        label: model.label,
        data: years.map((year) => yearValue(comparison.by_horizon_year, model.model, year, "median_rmse_mm")),
        borderColor: model.colour,
        backgroundColor: model.colour,
        borderWidth: model.is_model_shown ? 2.6 : 1.6,
        pointStyle: POINT_STYLES[model.marker],
        pointRotation: POINT_ROTATION[model.marker] ?? 0,
        pointRadius: 5,
        pointHoverRadius: 6,
      })),
    };
  }, [comparison, models]);
  const options = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    scales: {
      x: { title: { display: true, text: "Years ahead" }, grid: { display: false } },
      y: { title: { display: true, text: "Typical error, RMSE (mm)" }, beginAtZero: true, grid: { color: GRID_COLOUR } },
    },
    plugins: {
      legend: { labels: { usePointStyle: true, boxHeight: 7 } },
      tooltip: { callbacks: { label: (item) => `${item.dataset.label}: ${item.raw.toFixed(1)} mm` } },
    },
  };
  return (
    <figure className="chart">
      <figcaption className="chart-title">Typical error by years ahead</figcaption>
      <div className="chart-box chart-box-tall">
        <Line
          data={chartData}
          options={options}
          role="img"
          aria-label="Line graph of each model's typical forecast error in mm for forecast years 1 to 5."
        />
      </div>
      <p className="chart-source">
        The middle district's RMSE on the reporting cut-offs, in mm of stored water. Lower is better.
      </p>
    </figure>
  );
}

export function CoverageChart({ comparison, models, meta }) {
  const promised = Math.round(meta.interval_width * 100);
  const band = bandName(meta);
  const withoutBand = models.filter((model) => !model.has_band).map((model) => model.label);
  const chartData = useMemo(() => {
    const years = yearsOf(comparison);
    return {
      labels: years.map((year) => `Year ${year}`),
      datasets: [
        ...models
          .filter((model) => model.has_band)
          .map((model) => ({
            label: model.label,
            data: years.map((year) => yearValue(comparison.by_horizon_year, model.model, year, "coverage_pct")),
            borderColor: model.colour,
            backgroundColor: model.colour,
            borderWidth: model.is_model_shown ? 2.6 : 1.6,
            pointStyle: POINT_STYLES[model.marker],
            pointRotation: POINT_ROTATION[model.marker] ?? 0,
            pointRadius: 5,
            pointHoverRadius: 6,
          })),
        {
          label: `Promised: ${promised}%`,
          data: years.map(() => promised),
          borderColor: MUTED_COLOUR,
          borderDash: [5, 4],
          borderWidth: 1.5,
          pointRadius: 0,
          pointHoverRadius: 0,
        },
      ],
    };
  }, [comparison, models, promised]);
  const options = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    scales: {
      x: { title: { display: true, text: "Years ahead" }, grid: { display: false } },
      y: {
        title: { display: true, text: `Real values inside the ${band} (%)` },
        suggestedMin: 50,
        max: 100,
        grid: { color: GRID_COLOUR },
      },
    },
    plugins: {
      legend: { labels: { usePointStyle: true, boxHeight: 7 } },
      tooltip: { callbacks: { label: (item) => `${item.dataset.label}: ${item.raw.toFixed(1)}%` } },
    },
  };
  return (
    <figure className="chart">
      <figcaption className="chart-title">How often the real value fell inside the {band}</figcaption>
      <div className="chart-box chart-box-tall">
        <Line
          data={chartData}
          options={options}
          role="img"
          aria-label={`Line graph of how often the real value fell inside each model's ${band}, forecast years 1 to 5.`}
        />
      </div>
      <p className="chart-source">
        All districts and reporting cut-offs together. Close to {promised}% is right; well below means the band is
        too narrow.
        {withoutBand.length > 0 && ` ${withoutBand.join(" and ")} ${withoutBand.length === 1 ? "gives" : "give"} no band.`}
      </p>
    </figure>
  );
}

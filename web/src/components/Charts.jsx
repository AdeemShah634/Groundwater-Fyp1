// All the graphs: groundwater, rainfall, error by year and how often the 80% range was right.

import { useMemo } from "react";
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
import { bandName, mm, monthLabel, signed, trendWord } from "../format.js";
import { TRACK_RECORD_YEAR_TICK_STEP, YEAR_TICK_STEP } from "../settings.js";

const POINT_STYLES = { o: "circle", s: "rect", "^": "triangle" };
const NEAR_LOWEST = "Close to the lowest level on record";
const STORED_WATER = "Values are district averages of stored water, not the depth of water in a well.";
const GROUNDWATER_SOURCE = "Source: NASA GLDAS-2.2 GRACE-DA";
const RAINFALL_SOURCE = "Source: CHIRPS";

const pageStyle = getComputedStyle(document.documentElement);
const token = (name) => pageStyle.getPropertyValue(name).trim();

ChartJS.register(BarElement, CategoryScale, Filler, Legend, LinearScale, LineElement, PointElement, Tooltip);
ChartJS.defaults.font.family = token("--font");
ChartJS.defaults.color = token("--chart-text");
ChartJS.defaults.animation = false;

const TEXT_COLOUR = token("--chart-text");
const INK_COLOUR = token("--ink");
const REAL_COLOUR = token("--chart-real");
const RAIN_COLOUR = token("--chart-rain");
const GRID_COLOUR = token("--chart-grid");
const MUTED_COLOUR = token("--chart-muted");
const TREND_COLOUR = token("--chart-trend");
const SHADE_GAP = token("--chart-shade-gap");
const SHADE_FORECAST = token("--chart-shade-forecast");

function faint(hex, opacity) {
  const [red, green, blue] = [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16));
  return `rgba(${red}, ${green}, ${blue}, ${opacity})`;
}

const empty = (count) => Array(count).fill(null);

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
    if (options.horizon == null) return;
    const { ctx, chartArea, scales } = chart;
    const half = (scales.x.getPixelForValue(1) - scales.x.getPixelForValue(0)) / 2;
    const x = Math.min(scales.x.getPixelForValue(options.horizon.after) + half, chartArea.right);
    ctx.save();
    ctx.strokeStyle = INK_COLOUR;
    ctx.lineWidth = 1.5;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(x, chartArea.top);
    ctx.lineTo(x, chartArea.bottom);
    ctx.stroke();
    ctx.fillStyle = INK_COLOUR;
    ctx.font = `11px ${ChartJS.defaults.font.family}`;
    const width = ctx.measureText(options.horizon.label).width;
    ctx.fillText(options.horizon.label, x + 4 + width > chartArea.right ? x - 4 - width : x + 4, chartArea.top + 26);
    ctx.restore();
  },
};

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

function newestMonths(monthly, count) {
  if (!count || count >= monthly.months.length) return monthly;
  const start = monthly.months.length - count;
  return Object.fromEntries(
    Object.entries(monthly).map(([key, value]) => [key, Array.isArray(value) ? value.slice(start) : value]),
  );
}

export function GroundwaterChart({ name, monthly: record, forecast, model, meta, contextMonths, horizonMonths }) {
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
          fill: "-1",
        },
        {
          label: `Forecast: ${model.label} (most likely path)`,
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
    const horizon =
      horizonMonths == null ? null : { after: realCount + horizonMonths - 1, label: `H = ${horizonMonths} months` };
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
          onClick: null,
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
                if (monthly.on_floor[index]) lines.push(`▼ ${NEAR_LOWEST}`);
                if (monthly.grace_gap[index]) lines.push("Between the GRACE missions");
              } else {
                const position = index - realCount;
                if (forecast.below_floor[position]) lines.push("▼ Below the lowest level on record");
                else if (forecast.on_floor[position]) lines.push(`▼ ${NEAR_LOWEST}`);
              }
              return lines;
            },
          },
        },
        monthMarks: { stretches, horizon },
      },
    };
  }, [labels, meta.grace_gap, realCount, forecast, monthly, band, tickStep, horizonMonths]);

  return (
    <figure className="chart">
      <figcaption className="chart-title">Groundwater storage: real record and forecast ({model.label})</figcaption>
      <div className="chart-box chart-box-tall">
        <Line
          data={chartData}
          options={options}
          plugins={[monthMarks]}
          role="img"
          aria-label={`Line graph of ${name}'s monthly groundwater storage in mm, real from ${monthLabel(monthly.months[0])} to ${monthLabel(monthly.months[realCount - 1])}, then the forecast (${model.label}) with its ${band} to ${monthLabel(labels[labels.length - 1])}.${horizonMonths == null ? "" : ` A dashed line marks H = ${horizonMonths} months, where the reliable horizon ends.`}`}
        />
      </div>
      <p className="chart-source">
        ▼ Close to or below the lowest level on record. Grey: between the GRACE missions. {STORED_WATER}{" "}
        {GROUNDWATER_SOURCE}.
      </p>
    </figure>
  );
}

export function RecordChart({ name, monthly, row, meta }) {
  const labels = monthly.months;
  const last = labels.length - 1;
  const { trend } = row;
  const trendLabel = `Trend (Sen's slope): ${signed(trend.sen_slope_mm_per_year)} mm/year, ${trendWord(row)}`;
  const floorLabel = `Lowest level on record: ${mm(row.floor_mm)}`;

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
          filter: (item) => item.datasetIndex === 0,
          callbacks: {
            title: (items) => monthLabel(labels[items[0].dataIndex]),
            label: (item) => `${item.dataset.label}: ${item.raw.toFixed(1)} mm`,
            afterBody: (items) => {
              const index = items[0].dataIndex;
              const lines = [];
              if (monthly.on_floor[index]) lines.push(`▼ ${NEAR_LOWEST}`);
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
        ▼ {NEAR_LOWEST}. Grey: between the GRACE missions. {STORED_WATER} {GROUNDWATER_SOURCE}.
      </p>
    </figure>
  );
}

export function RainfallChart({ name, monthly }) {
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
      <p className="chart-source">{RAINFALL_SOURCE}.</p>
    </figure>
  );
}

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
        label: model.plain_label,
        data: years.map((year) => yearValue(comparison.by_horizon_year, model.model, year, "median_rmse_mm")),
        borderColor: model.colour,
        backgroundColor: model.colour,
        borderWidth: model.is_model_shown ? 2.6 : 1.6,
        pointStyle: POINT_STYLES[model.marker],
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
      <p className="chart-source">Error in a typical district in the second test period. Lower is better.</p>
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
            label: model.plain_label,
            data: years.map((year) => yearValue(comparison.by_horizon_year, model.model, year, "coverage_pct")),
            borderColor: model.colour,
            backgroundColor: model.colour,
            borderWidth: model.is_model_shown ? 2.6 : 1.6,
            pointStyle: POINT_STYLES[model.marker],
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
        All districts, second test period. Close to {promised}% is good; much lower means the range is too narrow.
        {withoutBand.length > 0 && ` ${withoutBand.join(" and ")} ${withoutBand.length === 1 ? "gives" : "give"} no range.`}
      </p>
    </figure>
  );
}

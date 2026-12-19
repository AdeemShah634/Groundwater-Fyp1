import { useMemo, useState } from "react";
import { useAnswers } from "../api.js";
import { count, mm, monthLabel, signed, trendWord } from "../format.js";
import { RainfallChart, RecordChart } from "../components/Charts.jsx";
import DistrictPicker from "../components/DistrictPicker.jsx";
import { ErrorMessage, Loading } from "../components/Status.jsx";

const COLUMNS = [
  { key: "name", label: "District", text: true, value: (row) => row.name },
  { key: "latest", wide: true, value: (row) => row.latest_mm },
  { key: "difference", label: "Against long-term average (mm)", value: (row) => row.difference_mm },
  { key: "trend", label: "Trend (mm/year)", value: (row) => row.trend.sen_slope_mm_per_year },
  { key: "population", label: "Population", wide: true, value: (row) => row.demand.population_2023 },
  { key: "tubewells", label: "Tubewells", wide: true, value: (row) => row.demand.tubewells_total },
];

export default function DatasetPage({ meta, districts, districtId, onDistrict }) {
  const answer = useAnswers(["/api/dataset"]);
  if (answer.loading) return <Loading text="Loading the dataset…" />;
  if (answer.error) return <ErrorMessage error={answer.error} onRetry={answer.retry} />;

  const [data] = answer.data;
  const row = data.districts.find((item) => item.district_id === districtId) ?? data.districts[0];

  return (
    <div className="stack dataset-page">
      <header className="page-intro">
        <p className="eyebrow">FYP-I deliverable · cleaned district-wise GRACE, rainfall and demand dataset</p>
        <h1>Dataset Explorer</h1>
        <p className="lead">
          {districts.length} districts × {row.quality.months} months of groundwater storage and rainfall (
          {monthLabel(meta.first_month)} – {monthLabel(meta.last_month)}), with each district's population and
          tubewells. Choose a district, or download the whole dataset.
        </p>
      </header>

      <section className="card card-stack">
        <div className="explorer-head">
          <h2 className="explorer-name">{row.name}</h2>
          <DistrictPicker districts={districts} selectedId={row.district_id} onSelect={onDistrict} />
          <div className="downloads" aria-label="Downloads">
            <a className="button" href="/api/download/monthly.csv" download>
              Download monthly data (CSV)
            </a>
            <a className="button" href="/api/download/demand.csv" download>
              Download demand data (CSV)
            </a>
          </div>
        </div>
        <div className="facts">
          <div className="fact">
            <span className="fact-label">Newest month · {monthLabel(data.latest_month)}</span>
            <span className="fact-value">{mm(row.latest_mm)}</span>
          </div>
          <div className="fact">
            <span className="fact-label">Last 12 months against the long-term average</span>
            <span className="fact-value">{signed(row.difference_mm, 1)} mm</span>
            <span className="fact-sub">
              {row.below_long_term ? "Below the long-term average" : "At or above the long-term average"}
            </span>
          </div>
          <div className="fact">
            <span className="fact-label">Trend since {meta.first_month.slice(0, 4)} (Sen's slope)</span>
            <span className="fact-value">{signed(row.trend.sen_slope_mm_per_year)} mm/year</span>
            <span className="fact-sub">{trendWord(row)}</span>
          </div>
        </div>
        <DistrictMonths key={row.district_id} row={row} meta={meta} />
      </section>

      <div className="chart-grid">
        <DemandCard row={row} />
        <QualityCard data={data} meta={meta} />
      </div>

      <DistrictTable data={data} chosenId={row.district_id} onDistrict={onDistrict} />
    </div>
  );
}

function DistrictMonths({ row, meta }) {
  const answer = useAnswers([`/api/districts/${row.district_id}/monthly`]);
  if (answer.loading) return <Loading text={`Loading ${row.name}'s months…`} />;
  if (answer.error) return <ErrorMessage error={answer.error} onRetry={answer.retry} />;
  const [monthly] = answer.data;
  return (
    <div className="explorer-charts">
      <RecordChart name={row.name} monthly={monthly} row={row} meta={meta} />
      <RainfallChart name={row.name} monthly={monthly} />
    </div>
  );
}

function DemandCard({ row }) {
  const { demand } = row;
  const notes = row.notes.filter((note) => !note.includes("ownership"));
  return (
    <section className="card card-stack">
      <h2>Demand · {row.name}</h2>
      <div className="facts">
        <div className="fact">
          <span className="fact-label">Population 2023</span>
          <span className="fact-value">{count(demand.population_2023)}</span>
        </div>
        <div className="fact">
          <span className="fact-label">Tubewells 2024</span>
          <span className="fact-value">
            {count(demand.tubewells_total)}
            {demand.tubewells_estimated && <small>estimated</small>}
          </span>
        </div>
      </div>
      {notes.map((note) => (
        <p key={note} className="callout callout-warning">
          {note}
        </p>
      ))}
      <p className="note">Source: PBS Census 2023 (Table 1), Agricultural Census 2024 (Table 8.11).</p>
    </section>
  );
}

function QualityCard({ data, meta }) {
  const total = (key) => data.districts.reduce((sum, row) => sum + row.quality[key], 0);
  const values = count(total("months"));
  const items = [
    ["Districts covered", count(data.districts.length)],
    ["Period", `${monthLabel(meta.first_month)} – ${monthLabel(meta.last_month)}`],
    ["Missing groundwater values", `${count(total("missing_groundwater"))} of ${values}`],
    ["Missing rainfall values", `${count(total("missing_rainfall"))} of ${values}`],
  ];
  return (
    <section className="card card-stack">
      <h2>Data quality · all districts</h2>
      <dl className="quality-list">
        {items.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function DistrictTable({ data, chosenId, onDistrict }) {
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState({ key: "name", ascending: true });

  const rows = useMemo(() => {
    const wanted = query.trim().toLowerCase();
    const column = COLUMNS.find((item) => item.key === sort.key);
    const direction = sort.ascending ? 1 : -1;
    return data.districts
      .filter((row) => row.name.toLowerCase().includes(wanted))
      .sort((first, second) => {
        const a = column.value(first);
        const b = column.value(second);
        return (typeof a === "string" ? a.localeCompare(b) : a - b) * direction || first.name.localeCompare(second.name);
      });
  }, [data.districts, query, sort]);

  const sortBy = (key) =>
    setSort((previous) => ({ key, ascending: previous.key === key ? !previous.ascending : true }));
  const headings = { latest: `${monthLabel(data.latest_month)} (mm)` };

  const choose = (districtId) => {
    onDistrict(districtId);
    window.scrollTo({ top: 0 });
  };

  return (
    <section className="card">
      <div className="page-head">
        <h2 className="card-title">All {data.districts.length} districts</h2>
        <label className="search">
          <span className="visually-hidden">Search the districts</span>
          <input
            type="search"
            placeholder="Search districts…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
      </div>
      <div className="table-wrap">
        <table className="dataset-table">
          <thead>
            <tr>
              {COLUMNS.map((column) => {
                const active = sort.key === column.key;
                return (
                  <th
                    key={column.key}
                    scope="col"
                    className={[column.text ? "" : "num", column.wide ? "wide" : ""].join(" ").trim() || undefined}
                    aria-sort={active ? (sort.ascending ? "ascending" : "descending") : "none"}
                  >
                    <button type="button" className="sort-button" onClick={() => sortBy(column.key)}>
                      {headings[column.key] ?? column.label}
                      <span className="sort-mark" aria-hidden="true">
                        {active ? (sort.ascending ? "▲" : "▼") : "↕"}
                      </span>
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.district_id} className={row.district_id === chosenId ? "row-shown" : undefined}>
                <td>
                  <button type="button" className="button-link" onClick={() => choose(row.district_id)}>
                    {row.name}
                  </button>
                </td>
                <td className="num wide">{row.latest_mm.toFixed(1)}</td>
                <td className="num">{signed(row.difference_mm, 1)}</td>
                <td className="num">
                  {signed(row.trend.sen_slope_mm_per_year)}{" "}
                  <span className="trend-word">{trendWord(row)}</span>
                </td>
                <td className="num wide">{count(row.demand.population_2023)}</td>
                <td className="num wide">
                  {count(row.demand.tubewells_total)}
                  {row.demand.tubewells_estimated && " (estimated)"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="empty">No district matches “{query}”.</p>}
      </div>
      <p className="note">
        (weak) means the change is small compared with the district's normal ups and downs, so the trend test cannot
        confirm it.
      </p>
    </section>
  );
}

// About & data sources (step F2): where the data come from, the steps from satellite to forecast, how the system is
// built, and what the results cannot tell. The sources and the limitations' wording come from the API (core/config.py).

// The steps of the pipeline; the last one belongs to the second part of the project
const STEPS = [
  {
    name: "Ingest",
    text: "Google Earth Engine averages NASA's groundwater and CHIRPS rainfall over each district, month by month; "
      + "the PBS census tables give population and tubewells.",
  },
  {
    name: "Process",
    text: "Python (pandas) checks every value, flags gaps and incomplete months, and works out each district's trend "
      + "(Sen's slope). The results are stored in PostgreSQL with PostGIS.",
  },
  {
    name: "Forecast",
    text: "ARIMA and Prophet forecast 60 months ahead. A rolling-origin backtest compares their past forecasts with "
      + "what really happened.",
  },
  {
    name: "Visualize",
    later: true,
    text: "The GIS dashboard with the district risk map, the composite risk index and PDF reports.",
  },
];

const TIERS = [
  { name: "Presentation", tools: "React · Chart.js", text: "This website. It only asks the API for data." },
  {
    name: "Application",
    tools: "FastAPI (Python)",
    text: "Serves the results the pipeline saved, as JSON. It never fits a model while a visitor waits.",
  },
  {
    name: "Data",
    tools: "PostgreSQL + PostGIS, in Docker",
    text: "District shapes, monthly data, demand figures, forecasts and test results.",
  },
];

export default function AboutPage({ meta, districts }) {
  const mismatches = districts.filter((district) => district.boundary_mismatch).length;
  const limitations = [
    meta.notes.coverage,
    meta.notes.district_average,
    meta.notes.stored_water,
    meta.notes.consistent_with,
    `For ${mismatches} districts the map border and the census (PBS) border differ by more than 20% in area, so their `
      + "per-km² figures are approximate.",
    meta.notes.snapshots,
  ];

  return (
    <div className="stack about-page">
      <header className="page-intro">
        <p className="eyebrow">About the project</p>
        <h1>About &amp; data sources</h1>
        <p className="lead">
          Where the data come from, how they become a forecast, how the system is built, and what the results cannot
          tell.
        </p>
      </header>

      <section className="card">
        <h2>The {meta.sources.length} data sources</h2>
        <ul className="sources">
          {meta.sources.map((source) => (
            <li key={source.name}>
              <strong>{source.name}</strong>
              <span>{source.gives}.</span>
              <span className="note">
                {source.via} ·{" "}
                {source.links.map((link, index) => (
                  <span key={link.url}>
                    {index > 0 && " · "}
                    <a href={link.url} target="_blank" rel="noreferrer">
                      {link.label}
                    </a>
                  </span>
                ))}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>From satellite to forecast</h2>
        <ol className="pipeline">
          {STEPS.map((step) => (
            <li key={step.name} className={step.later ? "pipeline-later" : undefined}>
              <strong>
                {step.name}
                {step.later && <span className="badge badge-quiet">FYP-II</span>}
              </strong>
              <span>{step.text}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className="card">
        <h2>Three tiers</h2>
        <ol className="tiers">
          {TIERS.map((tier) => (
            <li key={tier.name}>
              <span className="fact-label">{tier.name}</span>
              <strong>{tier.tools}</strong>
              <span>{tier.text}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className="card">
        <h2>Limitations</h2>
        <ul className="limitations">
          {limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}

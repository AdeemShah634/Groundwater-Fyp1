// The About page: the data sources, how to read the numbers, and how the system is built.

import { Fragment } from "react";

export const SOURCES = [
  {
    name: "NASA GLDAS-2.2 CLSM GRACE-DA",
    gives: "Monthly groundwater storage for each district",
    via: "Google Earth Engine",
    links: [
      {
        label: "NASA dataset page",
        url: "https://www.earthdata.nasa.gov/data/catalog/ges-disc-gldas-clsm025-da1-d-2.2",
      },
    ],
  },
  {
    name: "CHIRPS",
    gives: "Monthly rainfall for each district",
    via: "Google Earth Engine",
    links: [{ label: "CHIRPS dataset page", url: "https://www.chc.ucsb.edu/data/chirps" }],
  },
  {
    name: "PBS 7th Population & Housing Census 2023, Table 1",
    gives: "Population of each district in 2023",
    via: "Pakistan Bureau of Statistics",
    links: [
      {
        label: "Table 1 (PDF)",
        url: "https://www.pbs.gov.pk/wp-content/uploads/census_tables/tables/table_1_balochistan_districts.pdf",
      },
    ],
  },
  {
    name: "PBS Agricultural Census 2024, Balochistan Tables 8.11 and 8.12",
    gives:
      "Number of tubewells in each district in 2024 (Table 8.11), and the share of them individually owned "
      + "(Table 8.12)",
    note: "Table 8.11 lists tubewells and lift pumps together; only the tubewells are counted.",
    via: "Pakistan Bureau of Statistics",
    links: [
      { label: "Table 8.11 (Excel)", url: "https://www.pbs.gov.pk/wp-content/uploads/2020/07/Table-8.11.xlsx" },
      { label: "Table 8.12 (Excel)", url: "https://www.pbs.gov.pk/wp-content/uploads/2020/07/Table-8.12.xlsx" },
    ],
  },
  {
    name: "FAO GAUL 2024, level 2",
    gives: "District boundaries for the map",
    via: "Google Earth Engine community catalogue",
    links: [{ label: "Catalogue page", url: "https://gee-community-catalog.org/projects/gaul/" }],
  },
];

const READING_NOTES = [
  "Groundwater is the amount of water stored underground, in millimetres, averaged over a whole district. It is not "
    + "a well measurement.",
  "NASA's model does not include pumping, so the data may not show the full effect of heavy tubewell use.",
  "The forecasts are estimates. Do not use them alone to decide where to drill.",
];

const STEPS = [
  {
    name: "Ingest",
    text: "Google Earth Engine averages NASA's groundwater and CHIRPS rainfall over each district, month by month. "
      + "The PBS census tables give population and tubewells.",
  },
  {
    name: "Process",
    text: "Python (pandas) checks every value, flags gaps and works out each district's trend. The results are "
      + "stored in PostgreSQL with PostGIS.",
  },
  {
    name: "Forecast",
    text: "ARIMA and Prophet forecast 60 months ahead. Backtesting checks their past forecasts against what really "
      + "happened.",
  },
  {
    name: "Visualize",
    later: true,
    text: "The GIS dashboard with the district risk map, the composite risk index and PDF reports.",
  },
];

const TIERS = [
  { name: "Presentation", tools: "React · Chart.js", text: "This website. It gets all its data from the API." },
  {
    name: "Application",
    tools: "FastAPI (Python)",
    text: "Sends the saved results to the website as JSON. No model runs while a visitor waits.",
  },
  {
    name: "Data",
    tools: "PostgreSQL + PostGIS, in Docker",
    text: "District shapes, monthly data, demand figures, forecasts and test results.",
  },
];

export default function AboutPage() {
  return (
    <div className="stack about-page">
      <header className="page-intro">
        <p className="eyebrow">About the project</p>
        <h1>About &amp; data sources</h1>
        <p className="lead">Where the data come from, how they become a forecast, and how the system is built.</p>
      </header>

      <section className="card">
        <h2>The {SOURCES.length} data sources</h2>
        <ul className="sources">
          {SOURCES.map((source) => (
            <li key={source.name}>
              <strong>{source.name}</strong>
              <span>{source.gives}.</span>
              {source.note && <span className="note">{source.note}</span>}
              <span className="note">
                {source.via}
                {source.links.map((link) => (
                  <Fragment key={link.url}>
                    {" · "}
                    <a href={link.url} target="_blank" rel="noreferrer">
                      {link.label}
                    </a>
                  </Fragment>
                ))}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>How to read the numbers</h2>
        <ul className="reading-notes">
          {READING_NOTES.map((note) => (
            <li key={note}>{note}</li>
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
    </div>
  );
}

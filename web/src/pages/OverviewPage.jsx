// The start page (step F2): what the project is, what the data cover, the headline finding, the study area, and the
// FYP-I deliverables beside the FYP-II scope from the approved proposal. Every number comes from the API.
import { useAnswers } from "../api.js";
import { dateLabel, monthLabel, monthName } from "../format.js";
import { routeHash } from "../route.js";
import StudyAreaMap from "../components/StudyAreaMap.jsx";
import { ErrorMessage, Loading } from "../components/Status.jsx";

// The approved proposal's deliverables (section 4C). Each FYP-I deliverable opens the page that shows it.
const FYP1_DELIVERABLES = [
  { text: "Approved proposal, literature review and dataset discovery", page: "about", link: "Data sources" },
  { text: "Cleaned district-wise GRACE, rainfall and demand dataset", page: "dataset", link: "Dataset Explorer" },
  { text: "Validated ARIMA/Prophet forecasting models", page: "models", link: "Model comparison" },
];
const FYP2_SCOPE = [
  "Interactive GIS dashboard with district risk map",
  "Composite risk index and exportable PDF reports",
  "Fully tested, deployed system and final report",
];

export default function OverviewPage({ meta, districts, boundaries }) {
  const answer = useAnswers(["/api/dataset"]);
  if (answer.loading) return <Loading text="Loading the overview…" />;
  if (answer.error) return <ErrorMessage error={answer.error} onRetry={answer.retry} />;

  const [data] = answer.data;
  const forecasting = meta.models.filter((model) => !model.is_yardstick);
  const notBelow = data.districts.filter((row) => !row.below_long_term).map((row) => row.name);
  const months = data.districts[0].quality.months;
  const [latestFrom, latestTo] = data.latest_period;

  return (
    <div className="stack overview-page">
      <header className="page-intro">
        <p className="eyebrow">Final year project · part I (FYP-I)</p>
        <h1>{meta.title}</h1>
        <p className="lead">
          Satellite groundwater (GRACE), rainfall and demand data for Balochistan, joined into one district-wise
          dataset. {forecasting.map((model) => model.label).join(" and ")} forecasts of groundwater 1 to 5 years
          ahead, tested on years they had never seen.
        </p>
      </header>

      <section className="overview-cards" aria-label="What the data cover">
        <div className="card summary-card">
          <p className="card-label">Districts</p>
          <p className="summary-big">{districts.length}</p>
          <p className="card-foot">Boundaries: FAO GAUL 2024</p>
        </div>
        <div className="card summary-card">
          <p className="card-label">Months</p>
          <p className="summary-big">
            {monthLabel(meta.first_month)} – {monthLabel(meta.last_month)}
          </p>
          <p className="card-foot">{months} months of every dataset</p>
        </div>
        <div className="card summary-card">
          <p className="card-label">Datasets</p>
          <p className="summary-big">{meta.datasets.length}</p>
          <p className="card-foot">{meta.datasets.join(" · ")}</p>
        </div>
        <div className="card summary-card">
          <p className="card-label">Models compared</p>
          <p className="summary-big">{forecasting.length}</p>
          <p className="card-foot">{forecasting.map((model) => model.label).join(" and ")}</p>
        </div>
        <div className="card summary-card">
          <p className="card-label">Data last updated</p>
          <p className="summary-big">{meta.last_run ? dateLabel(meta.last_run.finished_at) : "–"}</p>
          <p className="card-foot">Data to {monthLabel(meta.last_month)}</p>
        </div>
      </section>

      <section className="card headline">
        <p className="headline-text">
          {data.below_long_term} of {data.districts.length} districts are below their long-term average groundwater
          level ({monthName(data.latest_month)})
        </p>
        <p className="note">
          Below means: the district's average over the last 12 months ({monthLabel(latestFrom)} – {monthLabel(latestTo)}
          ) is lower than its average over all {data.long_term_years} such 12-month periods since{" "}
          {monthLabel(data.long_term_period[0])}.{notBelow.length > 0 && ` Not below: ${notBelow.join(", ")}.`}
        </p>
      </section>

      <div className="overview-grid">
        <section className="card">
          <h2>
            Study area: {districts.length} districts (FAO GAUL 2024)
          </h2>
          <StudyAreaMap boundaries={boundaries} label={`Outline map of Balochistan's ${districts.length} districts`} />
          <p className="note">{meta.notes.coverage}</p>
        </section>
        <div className="stack">
          <section className="card">
            <h2>FYP-I deliverables</h2>
            <ol className="deliverables">
              {FYP1_DELIVERABLES.map((item) => (
                <li key={item.page}>
                  <span>{item.text}</span>
                  <a href={routeHash(item.page)}>{item.link} →</a>
                </li>
              ))}
            </ol>
          </section>
          <section className="card">
            <h2>FYP-II scope (Jan–Jul 2027)</h2>
            <ul className="scope-list">
              {FYP2_SCOPE.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
            <p className="note">From the approved proposal: built in the second part of the project.</p>
          </section>
        </div>
      </div>
    </div>
  );
}

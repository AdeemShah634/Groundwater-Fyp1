// Model Comparison & Validation (the FYP-I deliverable "validated ARIMA/Prophet forecasting models"): every number on
// it comes from the API's stored backtest; the words around them are written here. Kept short for a short
// presentation (step F2): the detailed tables stay in docs/reports (part-05-accuracy.md, reliable-horizon.md and
// forecast-review.md).
import { useAnswers } from "../api.js";
import { bandName, mm, monthLabel } from "../format.js";
import { CoverageChart, ErrorByYearChart, GroundwaterChart, PastForecastsChart } from "../components/Charts.jsx";
import DistrictPicker from "../components/DistrictPicker.jsx";
import { ErrorMessage, Loading } from "../components/Status.jsx";
import { FORECAST_CONTEXT_MONTHS } from "../settings.js";

/** Take one error and another; return how much lower (or higher) the first is, in whole per cent, in words. */
function percentAgainst(score, other) {
  return `${Math.round((Math.abs(other - score) / other) * 100)}% ${score < other ? "lower" : "higher"}`;
}

/** Take a group of cut-offs; return the years of its first and last cut-off, such as '2009-2012'. */
function yearsOf(group) {
  return `${group.cutoffs[0].slice(0, 4)}-${group.cutoffs.at(-1).slice(0, 4)}`;
}

export default function ModelsPage({ meta, districts, districtId, onDistrict }) {
  const answer = useAnswers(["/api/model-accuracy"]);
  if (answer.loading) return <Loading text="Loading the forecast tests…" />;
  if (answer.error) return <ErrorMessage error={answer.error} onRetry={answer.retry} />;

  const [comparison] = answer.data;
  const choosing = comparison.groups.find((group) => group.used_for_tuning);
  const reporting = comparison.groups.find((group) => !group.used_for_tuning);
  // This page names the methods in plain words (the project owner's choice, step F2); other screens keep their names
  const models = meta.models.map((model) => ({ ...model, label: model.plain_label }));
  const forecasting = models.filter((model) => !model.is_yardstick);
  const yardsticks = models.filter((model) => model.is_yardstick);
  const shown = models.find((model) => model.is_model_shown);
  const rival = forecasting.find((model) => !model.is_model_shown);
  const scoreOf = (group, model) => group.models.find((row) => row.model === model.model);
  const lowest = (group) => Math.min(...group.models.map((row) => row.score_mm));
  const band = bandName(meta);

  // Line 1: the contest between the two forecasting models, on both groups of cut-offs
  const contest = [choosing, reporting].map((group) => ({
    shown: scoreOf(group, shown).score_mm,
    rival: scoreOf(group, rival).score_mm,
  }));
  const wonBoth = contest.every((round) => round.shown < round.rival);

  // Under the tables: the districts the model shown won on the reporting cut-offs, against every other method
  const reportingWins = scoreOf(reporting, shown).district_wins;
  const mostWins = models.every((model) => model === shown || scoreOf(reporting, model).district_wins < reportingWins);

  // Line 3: the band's hit rate and the error, by forecast year (reporting cut-offs)
  const years = comparison.by_horizon_year.filter((row) => row.model === shown.model);
  const coverage = years.map((row) => row.coverage_pct);
  const timesInTen = Math.round(coverage.reduce((sum, value) => sum + value, 0) / coverage.length / 10);
  const [firstYear, secondYear] = years;
  const cutoffCount = choosing.cutoffs.length + reporting.cutoffs.length;
  const chosen = districts.find((district) => district.district_id === districtId) ?? districts[0];

  return (
    <div className="stack models-page">
      <header className="page-intro">
        <p className="eyebrow">FYP-I deliverable · validated ARIMA/Prophet forecasting models</p>
        <h1>Model Comparison &amp; Validation</h1>
        <p className="lead">
          {forecasting.map((model) => model.label).join(" and ")} were tested in the same way, against each other and
          against {yardsticks.length} simple yardsticks, on years they had never seen.
        </p>
      </header>

      <section className="card" aria-label="Summary">
        <ol className="findings">
          <li>
            <p>
              <strong>
                {wonBoth
                  ? `${shown.label} beat ${rival.label} on both test periods.`
                  : `${shown.label} and ${rival.label} did not win the same test period.`}
              </strong>
              {shown.label}'s typical error was {percentAgainst(contest[0].shown, contest[0].rival)} than{" "}
              {rival.label}'s on the first test period and {percentAgainst(contest[1].shown, contest[1].rival)} on the
              second.
            </p>
          </li>
          <li>
            <p>
              <strong>Validated means tested on years the model never saw.</strong>
              Each forecast was made from the months up to a cut-off date only, then compared with the{" "}
              {meta.horizon_months} months that really followed, in all {districts.length} districts and from{" "}
              {cutoffCount} cut-offs.
            </p>
          </li>
          <li>
            <p>
              <strong>The honest limit.</strong>
              {shown.label}'s {band} held the real value in {Math.min(...coverage).toFixed(0)}% to{" "}
              {Math.max(...coverage).toFixed(0)}% of months, depending on the year ahead: about {timesInTen} times in
              10. Beyond the first months the forecasts move toward a normal year, because wet and dry years cannot be
              predicted: the middle district's typical error was {mm(firstYear.median_rmse_mm)} in year 1 and{" "}
              {mm(secondYear.median_rmse_mm)} in year 2.
            </p>
          </li>
        </ol>
      </section>

      <section className="card">
        <h2>How the test works</h2>
        <ol className="test-steps">
          <li>
            <b>1</b> Train on the months before a cut-off
          </li>
          <li>
            <b>2</b> Forecast the next {meta.horizon_months / 12} years
          </li>
          <li>
            <b>3</b> Compare with what really happened
          </li>
        </ol>
        <p className="plain-line">
          Test dates: {yearsOf(choosing)} to set up the models, {yearsOf(reporting)} for the final score.
        </p>
      </section>

      <section className="card">
        <h2>The {models.length} methods compared</h2>
        <div className="score-tables">
          {[choosing, reporting].map((group) => (
            <div className="table-wrap" key={group.group}>
              <table className="scores">
                <caption>
                  {group === choosing ? "Choosing" : "Reporting"} cut-offs, {monthLabel(group.cutoffs[0])}–
                  {group.cutoffs.at(-1).slice(0, 4)}
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Method</th>
                    <th scope="col" className="num">Typical error (mm)</th>
                    <th scope="col" className="num">Districts won</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((model) => {
                    const row = scoreOf(group, model);
                    const best = row.score_mm === lowest(group);
                    return (
                      <tr key={model.model} className={model.is_model_shown ? "row-shown" : undefined}>
                        <th scope="row">
                          <span className="model-dot" style={{ background: model.colour }} aria-hidden="true" />
                          {model.label}
                          {model.is_model_shown && <span className="badge badge-real">model shown</span>}
                        </th>
                        <td className={best ? "num best" : "num"}>
                          {row.score_mm.toFixed(2)}
                          {best && <span className="visually-hidden"> (lowest)</span>}
                        </td>
                        <td className="num">
                          {row.district_wins} of {group.districts}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ))}
        </div>
        <p className="plain-line">Simple guesses are the bar a real model must beat.</p>
        <p className="note">
          Typical error: the RMSE in each district over every forecast of the group, in mm of stored water, averaged
          over the {choosing.districts} districts; ● marks the lowest. A method wins a district when its error there is
          the lowest of all. {meta.notes.models}
        </p>
        <p className="callout">
          {shown.label} has the lowest error in {reportingWins} of {reporting.districts} districts on the reporting
          cut-offs{mostWins ? ", more than any other method" : ""}.
        </p>
      </section>

      <div className="chart-grid">
        <section className="card">
          <ErrorByYearChart comparison={comparison} models={models} />
        </section>
        <section className="card">
          <CoverageChart comparison={comparison} models={models} meta={meta} />
        </section>
      </div>

      <section className="card">
        <h2>Past forecasts against what really happened</h2>
        <div className="district-tools">
          <DistrictPicker districts={districts} selectedId={chosen.district_id} onSelect={onDistrict} />
        </div>
        <PastForecasts key={chosen.district_id} district={chosen} models={forecasting} meta={meta} />
      </section>

      <section className="card">
        <h2>
          {shown.label}'s forecast for the next {meta.horizon_months / 12} years · {chosen.name}
        </h2>
        <ShownForecast key={chosen.district_id} district={chosen} model={shown} meta={meta} />
      </section>
      <p className="note">{meta.notes.forecast}</p>
    </div>
  );
}

/** One district's past forecasts from the forecasting models, beside what really happened. */
function PastForecasts({ district, models, meta }) {
  const answer = useAnswers([
    `/api/districts/${district.district_id}/monthly`,
    ...models.map((model) => `/api/districts/${district.district_id}/track-record?model=${model.model}`),
  ]);
  if (answer.loading) return <Loading text={`Loading ${district.name}'s past forecasts…`} />;
  if (answer.error) return <ErrorMessage error={answer.error} onRetry={answer.retry} />;
  const [monthly, ...records] = answer.data;
  return (
    <PastForecastsChart name={district.name} monthly={monthly} records={records} models={models} meta={meta} />
  );
}

/** One district's forecast from the model shown, after the newest real years. */
function ShownForecast({ district, model, meta }) {
  const answer = useAnswers([
    `/api/districts/${district.district_id}/monthly`,
    `/api/districts/${district.district_id}/forecast?model=${model.model}`,
  ]);
  if (answer.loading) return <Loading text={`Loading ${district.name}'s forecast…`} />;
  if (answer.error) return <ErrorMessage error={answer.error} onRetry={answer.retry} />;
  const [monthly, forecast] = answer.data;
  return (
    <>
      <GroundwaterChart
        name={district.name}
        monthly={monthly}
        forecast={forecast}
        model={model}
        meta={meta}
        contextMonths={FORECAST_CONTEXT_MONTHS}
      />
      <p className="chart-note">The range is what matters: beyond the first months the line moves toward a normal year.</p>
    </>
  );
}

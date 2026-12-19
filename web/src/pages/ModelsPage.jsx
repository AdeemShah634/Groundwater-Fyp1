import { useAnswers } from "../api.js";
import { bandName, mm, monthLabel } from "../format.js";
import { CoverageChart, ErrorByYearChart, GroundwaterChart } from "../components/Charts.jsx";
import DistrictPicker from "../components/DistrictPicker.jsx";
import { ErrorMessage, Loading } from "../components/Status.jsx";
import { FORECAST_CONTEXT_MONTHS } from "../settings.js";

function percentAgainst(score, other) {
  return `${Math.round((Math.abs(other - score) / other) * 100)}% ${score < other ? "lower" : "higher"}`;
}

function yearsOf(group) {
  return `${group.cutoffs[0].slice(0, 4)}–${group.cutoffs.at(-1).slice(0, 4)}`;
}

export default function ModelsPage({ meta, districts, districtId, onDistrict }) {
  const answer = useAnswers(["/api/model-accuracy"]);
  if (answer.loading) return <Loading text="Loading the forecast tests…" />;
  if (answer.error) return <ErrorMessage error={answer.error} onRetry={answer.retry} />;

  const [comparison] = answer.data;
  const choosing = comparison.groups.find((group) => group.used_for_tuning);
  const reporting = comparison.groups.find((group) => !group.used_for_tuning);
  const models = meta.models;
  const forecasting = models.filter((model) => !model.is_yardstick);
  const yardstick = models.find((model) => model.is_yardstick);
  const shown = models.find((model) => model.is_model_shown);
  const rival = forecasting.find((model) => !model.is_model_shown);
  const scoreOf = (group, model) => group.models.find((row) => row.model === model.model);
  const lowest = (group, measure = "score_mm") => Math.min(...group.models.map((row) => row[measure]));
  const band = bandName(meta);
  const percent = Math.round(meta.interval_width * 100);
  const horizon = comparison.reliable_horizon;
  const horizonEnds = horizon.horizon_months < meta.horizon_months;

  const contest = [choosing, reporting].map((group) => ({
    shown: scoreOf(group, shown).score_mm,
    rival: scoreOf(group, rival).score_mm,
  }));
  const wonBoth = contest.every((round) => round.shown < round.rival);
  const lowestInBoth = [choosing, reporting].every((group) => scoreOf(group, shown).score_mm === lowest(group));

  const reportingWins = scoreOf(reporting, shown).district_wins;

  const years = comparison.by_horizon_year.filter((row) => row.model === shown.model);
  const coverage = years.map((row) => row.coverage_pct);
  const [firstYear, secondYear] = years;
  const cutoffCount = choosing.cutoffs.length + reporting.cutoffs.length;
  const chosen = districts.find((district) => district.district_id === districtId) ?? districts[0];

  return (
    <div className="stack models-page">
      <header className="page-intro">
        <p className="eyebrow">FYP-I deliverable · validated ARIMA/Prophet forecasting models</p>
        <h1>Model Comparison &amp; Validation</h1>
        <p className="lead">
          {forecasting.map((model) => model.label).join(" and ")} were tested on years they had never seen, and compared
          with each other and with a simple baseline.
        </p>
      </header>

      <section className="card" aria-label="Summary">
        <ol className="findings">
          <li>
            <p>
              <strong>
                {wonBoth
                  ? `${shown.label} performed better.`
                  : `${shown.label} did not perform better in both test periods.`}
              </strong>
              {shown.label}'s prediction error was {percentAgainst(contest[0].shown, contest[0].rival)} than{" "}
              {rival.label}'s in the first test period and {percentAgainst(contest[1].shown, contest[1].rival)} in the
              second.
            </p>
          </li>
          <li>
            <p>
              <strong>Tested on unseen data.</strong>
              The models were trained on past data only, then checked against the {meta.horizon_months} months that
              actually followed. This was repeated in all {districts.length} districts from {cutoffCount} test dates.
            </p>
          </li>
          <li>
            <p>
              <strong>Forecast accuracy.</strong>
              {shown.label} predictions are more accurate for the near future and become less certain over time. The
              typical prediction error was {mm(firstYear.median_rmse_mm)} in the first year and{" "}
              {mm(secondYear.median_rmse_mm)} in the second year. {shown.label}'s {percent}% prediction range included
              the actual groundwater values in {Math.min(...coverage).toFixed(0)}% to{" "}
              {Math.max(...coverage).toFixed(0)}% of cases, depending on the year ahead.
            </p>
          </li>
        </ol>
      </section>

      <section className="card">
        <h2>How the test works</h2>
        <ol className="test-steps">
          <li>
            <b>1</b> Train on the months before a test date
          </li>
          <li>
            <b>2</b> Forecast the next {meta.horizon_months / 12} years
          </li>
          <li>
            <b>3</b> Compare with what really happened
          </li>
        </ol>
        <p className="plain-line">
          Two test periods: {yearsOf(choosing)} to set up the models, and {yearsOf(reporting)} to measure their
          accuracy.
        </p>
      </section>

      <section className="card">
        <h2>The {models.length} methods compared</h2>
        <div className="score-tables">
          {[choosing, reporting].map((group) => (
            <div className="table-wrap" key={group.group}>
              <table className="scores">
                <caption>
                  {group === choosing ? "First" : "Second"} test period, {monthLabel(group.cutoffs[0])}–
                  {group.cutoffs.at(-1).slice(0, 4)}
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Method</th>
                    <th scope="col" className="num">Typical error, RMSE (mm)</th>
                    <th scope="col" className="num">MAE (mm)</th>
                    <th scope="col" className="num">Districts won</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((model) => {
                    const row = scoreOf(group, model);
                    const best = row.score_mm === lowest(group);
                    const bestMae = row.mae_mm === lowest(group, "mae_mm");
                    return (
                      <tr key={model.model} className={model.is_model_shown ? "row-shown" : undefined}>
                        <th scope="row">
                          <span className="model-dot" style={{ background: model.colour }} aria-hidden="true" />
                          {model.plain_label}
                          {model.is_model_shown && <span className="badge badge-real">model shown</span>}
                        </th>
                        <td className={best ? "num best" : "num"}>
                          {row.score_mm.toFixed(2)}
                          {best && <span className="visually-hidden"> (lowest)</span>}
                        </td>
                        <td className={bestMae ? "num best" : "num"}>
                          {row.mae_mm.toFixed(2)}
                          {bestMae && <span className="visually-hidden"> (lowest)</span>}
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
        <p className="plain-line">
          {yardstick.label} is a simple baseline that uses the same month from the previous year. It helps us check
          whether the forecasting models actually improve predictions.
        </p>
        <p className="note">
          RMSE measures how far a model's predictions are from the actual values. MAE is the average size of a miss;
          RMSE counts large misses more. Lower error means better predictions; ● marks the lowest.
        </p>
        <p className="callout">
          {shown.label} achieved the lowest prediction error in {reportingWins} out of {reporting.districts} districts in
          the second test period.
          {lowestInBoth && ` It performed better overall than ${rival.label} and the ${yardstick.label} baseline.`}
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

      <section className="card card-stack" aria-label="Reliable horizon">
        <h2>How far ahead the forecast is reliable</h2>
        <p className="headline-text">H = {horizon.horizon_months} months</p>
        <div className="facts">
          <div className="fact">
            <span className="fact-label">Rule a · lower error</span>
            <span className="fact-value">
              At least {horizon.min_districts} of {reporting.districts} districts
            </span>
            <span className="fact-sub">
              {shown.label} must have a lower prediction error than the {yardstick.label} model in at least{" "}
              {horizon.min_districts} districts.
            </span>
          </div>
          <div className="fact">
            <span className="fact-label">Rule b · {band}</span>
            <span className="fact-value">At least {horizon.min_coverage_pct}% of the time</span>
            <span className="fact-sub">
              The actual groundwater value must fall within {shown.label}'s {percent}% prediction range at least{" "}
              {horizon.min_coverage_pct}% of the time.
            </span>
          </div>
        </div>
        <p className="plain-line">
          Our testing shows that {shown.label} meets both reliability conditions for the first{" "}
          {horizon.horizon_months} months.
          {horizonEnds && " After that, its performance does not consistently meet the required conditions."}
        </p>
        <p className="note">
          Forecast reliability was checked using historical data from different testing periods. The{" "}
          {horizon.horizon_months}-month limit represents the period during which both reliability conditions were
          satisfied.
        </p>
      </section>

      <section className="card">
        <h2>
          {shown.label}'s forecast for the next {meta.horizon_months / 12} years · {chosen.name}
        </h2>
        <div className="district-tools">
          <DistrictPicker districts={districts} selectedId={chosen.district_id} onSelect={onDistrict} />
        </div>
        <ShownForecast
          key={chosen.district_id}
          district={chosen}
          model={shown}
          models={models}
          scores={reporting.by_district.filter((row) => row.district_id === chosen.district_id)}
          horizonMonths={horizon.horizon_months}
          meta={meta}
        />
      </section>
    </div>
  );
}

function ShownForecast({ district, model, models, scores, horizonMonths, meta }) {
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
        horizonMonths={horizonMonths}
      />
      <p className="chart-note">
        The chart shows {model.label}'s groundwater forecast for the selected district. The shaded area represents the{" "}
        {Math.round(meta.interval_width * 100)}% prediction range, showing the uncertainty in future estimates.
      </p>
      <p className="chart-note">
        {district.name}'s test errors in the second test period:{" "}
        {models
          .map((item) => {
            const row = scores.find((score) => score.model === item.model);
            return `${item.label} RMSE ${mm(row.rmse_mm)}, MAE ${mm(row.mae_mm)}`;
          })
          .join("; ")}
        .
      </p>
    </>
  );
}

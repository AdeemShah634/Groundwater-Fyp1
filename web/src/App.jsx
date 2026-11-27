import { lazy, Suspense, useEffect, useMemo } from "react";
import { useAnswers } from "./api.js";
import { routeHash, useRoute } from "./route.js";
import Header from "./components/Header.jsx";
import { ErrorMessage, Loading } from "./components/Status.jsx";
import AboutPage from "./pages/AboutPage.jsx";
import OverviewPage from "./pages/OverviewPage.jsx";

// The graphs' library (Chart.js) is fetched only when a page with graphs is opened, so the first page appears sooner
const DatasetPage = lazy(() => import("./pages/DatasetPage.jsx"));
const ModelsPage = lazy(() => import("./pages/ModelsPage.jsx"));

// What every page needs, asked for once when the dashboard opens
const START = ["/api/meta", "/api/districts", "/api/boundaries"];

export default function App() {
  const route = useRoute();
  const start = useAnswers(START);

  if (start.loading || start.error) {
    return (
      <main className="page page-status">
        {start.error ? (
          <ErrorMessage error={start.error} onRetry={start.retry} />
        ) : (
          <Loading text="Loading the dashboard…" />
        )}
      </main>
    );
  }
  return <Dashboard route={route} answers={start.data} />;
}

/** Take the three starting answers; return them with a look-up of the districts by id, made once. */
function prepare([meta, districts, boundaries]) {
  return {
    meta,
    districts,
    boundaries,
    districtsById: new Map(districts.map((district) => [district.district_id, district])),
  };
}

function Dashboard({ route, answers }) {
  const data = useMemo(() => prepare(answers), [answers]);
  const askedDistrict = Number(route.params.district);
  const selectedId = data.districtsById.has(askedDistrict) ? askedDistrict : null;

  useEffect(() => {
    document.title = `${data.meta.title} · Dashboard`;
  }, [data.meta.title]);

  // The Dataset Explorer and the model comparison keep their chosen district in the address, so it can be bookmarked
  const chooseOn = (page) => (districtId) => {
    window.location.hash = routeHash(page, { district: districtId });
  };

  return (
    <div className="app">
      <Header title={data.meta.title} districtCount={data.districts.length} page={route.page} />
      <main className="page">
        {route.page === "overview" && (
          <OverviewPage meta={data.meta} districts={data.districts} boundaries={data.boundaries} />
        )}
        {route.page === "dataset" && (
          <Suspense fallback={<Loading text="Loading the dataset…" />}>
            <DatasetPage
              meta={data.meta}
              districts={data.districts}
              districtId={selectedId}
              onDistrict={chooseOn("dataset")}
            />
          </Suspense>
        )}
        {route.page === "models" && (
          <Suspense fallback={<Loading text="Loading the forecast tests…" />}>
            <ModelsPage
              meta={data.meta}
              districts={data.districts}
              districtId={selectedId}
              onDistrict={chooseOn("models")}
            />
          </Suspense>
        )}
        {route.page === "about" && <AboutPage meta={data.meta} districts={data.districts} />}
      </main>
      <footer className="footer">
        <p>{data.meta.source_line}.</p>
        <p>
          {data.meta.notes.stored_water} {data.meta.notes.district_average}
        </p>
      </footer>
    </div>
  );
}

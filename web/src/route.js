// Reads the page and the district from the web address, for example #/dataset?district=28.

import { useEffect, useState } from "react";

const PAGES = ["overview", "dataset", "models", "about"];

function readRoute() {
  const [path, query = ""] = window.location.hash.replace(/^#\/?/, "").split("?");
  return {
    page: PAGES.includes(path) ? path : PAGES[0],
    params: Object.fromEntries(new URLSearchParams(query)),
  };
}

export function routeHash(page, params = {}) {
  const kept = Object.entries(params).filter(([, value]) => value != null && value !== "");
  const query = new URLSearchParams(kept).toString();
  return `#/${page}${query ? `?${query}` : ""}`;
}

export function useRoute() {
  const [route, setRoute] = useState(readRoute);
  useEffect(() => {
    const onChange = () => setRoute(readRoute());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

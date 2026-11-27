// The page and the chosen district live in the address after '#', for example #/dataset?district=28, so any view
// can be bookmarked or opened directly (the demo guide uses this).
import { useEffect, useState } from "react";

// The first page is the start page, shown for an empty or unknown address
const PAGES = ["overview", "dataset", "models", "about"];

/** Return the page and the settings written in the address now. */
function readRoute() {
  const [path, query = ""] = window.location.hash.replace(/^#\/?/, "").split("?");
  return {
    page: PAGES.includes(path) ? path : PAGES[0],
    params: Object.fromEntries(new URLSearchParams(query)),
  };
}

/** Take a page and its settings; return the address part after the page's name, starting with '#'. */
export function routeHash(page, params = {}) {
  const kept = Object.entries(params).filter(([, value]) => value != null && value !== "");
  const query = new URLSearchParams(kept).toString();
  return `#/${page}${query ? `?${query}` : ""}`;
}

/** Return the route, kept up to date when the address changes. */
export function useRoute() {
  const [route, setRoute] = useState(readRoute);
  useEffect(() => {
    const onChange = () => setRoute(readRoute());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

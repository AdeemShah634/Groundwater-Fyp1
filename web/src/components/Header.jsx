import { useEffect, useRef } from "react";
import { routeHash } from "../route.js";

const TABS = [
  { page: "overview", label: "Overview" },
  { page: "dataset", label: "Dataset Explorer" },
  { page: "models", label: "Model comparison" },
  { page: "about", label: "About" },
];

export default function Header({ title, districtCount, page }) {
  const tabs = useRef(null);
  // On a phone the tabs scroll sideways: the page open is brought into view
  useEffect(() => {
    tabs.current.querySelector(".tab-active")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [page]);

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <a className="brand" href={routeHash("overview")}>
          <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
            <path d="M16 3c5 7 9 12 9 17a9 9 0 0 1-18 0c0-5 4-10 9-17z" />
          </svg>
          <span>
            <span className="brand-title">{title}</span>
            <span className="brand-sub">District dashboard · {districtCount} districts</span>
          </span>
        </a>
        <nav className="tabs" aria-label="Pages" ref={tabs}>
          {TABS.map((tab) => (
            <a
              key={tab.page}
              href={routeHash(tab.page)}
              className={tab.page === page ? "tab tab-active" : "tab"}
              aria-current={tab.page === page ? "page" : undefined}
            >
              {tab.label}
            </a>
          ))}
        </nav>
      </div>
    </header>
  );
}

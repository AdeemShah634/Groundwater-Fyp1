// The bar at the top: the project title and the four page tabs.

import { useEffect, useRef, useState } from "react";
import { routeHash } from "../route.js";

const TABS = [
  { page: "overview", label: "Overview" },
  { page: "dataset", label: "Dataset Explorer" },
  { page: "models", label: "Model comparison" },
  { page: "about", label: "About" },
];

export default function Header({ title, districtCount, page }) {
  const tabs = useRef(null);
  const [hidden, setHidden] = useState({ left: false, right: false });

  useEffect(() => {
    const nav = tabs.current;
    const check = () => {
      const inner = nav.getBoundingClientRect().left + nav.clientLeft;
      const first = nav.firstElementChild.getBoundingClientRect();
      const last = nav.lastElementChild.getBoundingClientRect();
      setHidden({ left: first.left < inner - 1, right: last.right > inner + nav.clientWidth + 1 });
    };
    check();
    nav.addEventListener("scroll", check, { passive: true });
    window.addEventListener("resize", check);
    return () => {
      nav.removeEventListener("scroll", check);
      window.removeEventListener("resize", check);
    };
  }, []);

  useEffect(() => {
    tabs.current.querySelector(".tab-active")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [page]);

  const scrollTabs = (direction) => {
    const nav = tabs.current;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    nav.scrollBy({ left: direction * nav.clientWidth * 0.7, behavior: calm ? "auto" : "smooth" });
  };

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
        <div className={`tabs-wrap${hidden.left ? " more-left" : ""}${hidden.right ? " more-right" : ""}`}>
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
          <button type="button" className="tabs-more tabs-more-left" tabIndex={-1} aria-hidden="true"
                  onClick={() => scrollTabs(-1)}>
            <svg viewBox="0 0 16 16" focusable="false"><path d="M10 3 5 8l5 5" /></svg>
          </button>
          <button type="button" className="tabs-more tabs-more-right" tabIndex={-1} aria-hidden="true"
                  onClick={() => scrollTabs(1)}>
            <svg viewBox="0 0 16 16" focusable="false"><path d="m6 3 5 5-5 5" /></svg>
          </button>
        </div>
      </div>
    </header>
  );
}

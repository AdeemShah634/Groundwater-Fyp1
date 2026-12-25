// Gets data from the API and keeps each answer until the page is reloaded.

import { useCallback, useEffect, useState } from "react";

const answers = new Map();

const UNREACHABLE =
  "The dashboard cannot reach its data server (the API on port 8001). Start it, then press Try again.";

function fetchJson(path) {
  if (!answers.has(path)) {
    const request = fetch(path)
      .catch(() => {
        throw new Error(UNREACHABLE);
      })
      .then(async (response) => {
        const body = await response.json().catch(() => null);
        if (response.ok) return body;
        throw new Error(typeof body?.detail === "string" ? body.detail : UNREACHABLE);
      });
    request.catch(() => answers.delete(path));
    answers.set(path, request);
  }
  return answers.get(path);
}

export function useAnswers(paths) {
  const key = paths ? paths.join("|") : "";
  const [state, setState] = useState({ key: "", data: null, error: null });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!key) return undefined;
    let current = true;
    Promise.all(key.split("|").map(fetchJson)).then(
      (data) => current && setState({ key, data, error: null }),
      (error) => current && setState({ key, data: null, error }),
    );
    return () => {
      current = false;
    };
  }, [key, attempt]);

  const retry = useCallback(() => {
    setState({ key: "", data: null, error: null });
    setAttempt((count) => count + 1);
  }, []);
  const ready = state.key === key;
  return {
    data: ready ? state.data : null,
    error: ready ? state.error : null,
    loading: Boolean(key) && !ready,
    retry,
  };
}

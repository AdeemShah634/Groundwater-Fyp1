// The only place the website talks to the API. Each answer is asked for once and then kept, so reopening a page or
// a district never asks again (CLAUDE.md section 7b).
import { useCallback, useEffect, useState } from "react";

const answers = new Map();

const UNREACHABLE =
  "The dashboard cannot reach its data server (the API on port 8001). Start it, then press Try again.";

/** Take an address such as '/api/meta'; return a promise of its JSON answer, or of an Error with a clear message. */
function fetchJson(path) {
  if (!answers.has(path)) {
    const request = fetch(path)
      .catch(() => {
        throw new Error(UNREACHABLE);
      })
      .then(async (response) => {
        const body = await response.json().catch(() => null);
        if (response.ok) return body;
        // The API explains its errors in "detail"; anything else means the API itself did not answer
        throw new Error(typeof body?.detail === "string" ? body.detail : UNREACHABLE);
      });
    request.catch(() => answers.delete(path)); // A failed answer is not kept, so Try again asks again
    answers.set(path, request);
  }
  return answers.get(path);
}

/** Take a list of addresses (or null for none); return { data, error, loading, retry } for a component. */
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
  const ready = state.key === key; // An answer for other addresses is never shown as this one's
  return {
    data: ready ? state.data : null,
    error: ready ? state.error : null,
    loading: Boolean(key) && !ready,
    retry,
  };
}

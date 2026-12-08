const API = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export async function createRun(query) {
  const res = await fetch(`${API}/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });
  if (!res.ok) {
    let detail = "";
    try {
      detail = (await res.json()).detail;
    } catch {
      /* no JSON body */
    }
    if (res.status === 422) {
      throw new Error("Query must be between 3 and 500 characters.");
    }
    if (res.status === 429) {
      throw new Error(
        typeof detail === "string" && detail
          ? detail
          : "The server is busy. Try again in a moment."
      );
    }
    throw new Error(`Could not start research (HTTP ${res.status}). Is the backend running?`);
  }
  const { run_id } = await res.json();
  return run_id;
}

// Opens the SSE stream. Returns a function that cancels it.
export function streamRun(runId, { onStep, onDone, onError }) {
  const es = new EventSource(`${API}/research/${runId}/stream`);
  let finished = false;

  const close = () => {
    finished = true;
    es.close(); // stops EventSource from auto-reconnecting (which would 404)
  };

  es.addEventListener("step", (e) => onStep(JSON.parse(e.data)));

  es.addEventListener("done", (e) => {
    close();
    onDone(JSON.parse(e.data));
  });

  // "error" fires for both our server's error event (has e.data)
  // and native connection failures (no e.data)
  es.addEventListener("error", (e) => {
    if (finished) return;
    close();
    let message = "Connection to the server was lost.";
    if (e.data) {
      try {
        message = JSON.parse(e.data).message || message;
      } catch {
        /* keep default */
      }
    }
    onError(message);
  });

  return close;
}
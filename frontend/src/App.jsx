import { useEffect, useRef, useState } from "react";
import { createRun, streamRun } from "./api";
import Timeline from "./components/Timeline";
import Report from "./components/Report";
import "./App.css";

const EXAMPLES = [
  "What are the main differences between LangGraph and LangChain?",
  "How does retrieval-augmented generation reduce hallucinations?",
  "Compare vector databases: Qdrant vs Pinecone vs pgvector",
];

export default function App() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("idle"); // idle | running | done | error
  const [steps, setSteps] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const cancelRef = useRef(null);

  // close the stream if the component unmounts mid-run
  useEffect(() => () => cancelRef.current?.(), []);

  async function start(q) {
    const text = q.trim();
    if (text.length < 3 || status === "running") return;

    cancelRef.current?.();
    setStatus("running");
    setSteps([]);
    setResult(null);
    setError("");

    try {
      const runId = await createRun(text);
      cancelRef.current = streamRun(runId, {
        onStep: (s) => setSteps((prev) => [...prev, s]),
        onDone: (r) => {
          setResult(r);
          setStatus("done");
        },
        onError: (msg) => {
          setError(msg);
          setStatus("error");
        },
      });
    } catch (e) {
      setError(e.message);
      setStatus("error");
    }
  }

  function onSubmit(e) {
    e.preventDefault();
    start(query);
  }

  const running = status === "running";

  return (
    <main className="app">
      <header>
        <h1>AI Research Assistant</h1>
        <p className="tagline">
          Searches the web, grades the sources, and writes a cited report.
        </p>
      </header>

      <form className="search" onSubmit={onSubmit}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask a research question…"
          maxLength={500}
          disabled={running}
          autoFocus
        />
        <button type="submit" disabled={running || query.trim().length < 3}>
          {running ? "Researching…" : "Research"}
        </button>
      </form>

      {status === "idle" && (
        <div className="examples">
          <span>Try:</span>
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              className="chip"
              onClick={() => {
                setQuery(ex);
                start(ex);
              }}
            >
              {ex}
            </button>
          ))}
        </div>
      )}

      <Timeline steps={steps} running={running} />

      {status === "error" && (
        <div className="error" role="alert">
          <strong>Something went wrong.</strong> {error}
        </div>
      )}

      {result && (<Report
    report={result.report}
    citations={result.citations} verification={result.verification}/>)}
    </main>
  );
}
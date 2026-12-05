const LABELS = {
  plan: "Planning search queries",
  search: "Searching the web",
  grade: "Grading sources",
  rewrite: "Not enough evidence, rewriting queries",
  synthesize: "Writing the report",
  verify: "Verifying claims against sources",
};

function Detail({ step }) {
  switch (step.node) {
    case "plan":
    case "rewrite":
      return (
        <ul className="queries">
          {step.sub_questions.map((q) => (
            <li key={q}>{q}</li>
          ))}
        </ul>
      );
    case "search":
      return <p className="detail">{step.pages_seen} pages collected so far</p>;
    case "grade":
      return <p className="detail">{step.relevant_chunks} relevant passages kept</p>;
    case "verify":
      return (
        <p className="detail">
          {step.skipped
            ? "Verification skipped"
            : `${step.supported}/${step.checked} claims fully supported, ${step.removed} removed`}
        </p>
      );
      default:
      return null;
  }
}

export default function Timeline({ steps, running }) {
  if (steps.length === 0 && !running) return null;

  return (
    <ol className="timeline">
      {steps.map((s, i) => (
        <li key={i} className="step done">
          <span className="dot" />
          <div>
            <strong>{LABELS[s.node] || s.node}</strong>
            <Detail step={s} />
          </div>
        </li>
      ))}
      {running && (
        <li className="step active">
          <span className="dot pulse" />
          <div>
            <strong>Working…</strong>
          </div>
        </li>
      )}
    </ol>
  );
}
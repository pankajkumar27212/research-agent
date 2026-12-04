import { useState } from "react";
import ReactMarkdown from "react-markdown";

// Turn [1], [2][3] and [1, 2] in the text into links to the source URLs
function linkCitations(markdown, citations) {
  const byId = Object.fromEntries(citations.map((c) => [c.id, c]));
  return markdown.replace(/\[(\d+(?:\s*,\s*\d+)*)\]/g, (match, group) => {
    const links = group.split(",").map((s) => {
      const id = Number(s.trim());
      const src = byId[id];
      if (!src) return `[${id}]`;
      const safeUrl = src.url.replace(/\(/g, "%28").replace(/\)/g, "%29");
      return `[\\[${id}\\]](${safeUrl} "${src.title.replace(/"/g, "'")}")`;
    });
    return links.join("");
  });
}

function ExternalLink({ href, children, title }) {
  return (
    <a href={href} title={title} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}

export default function Report({ report, citations }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(report);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard blocked, ignore */
    }
  }

  return (
    <article className="report">
      <div className="report-actions">
        <button className="ghost" onClick={copy}>
          {copied ? "Copied" : "Copy markdown"}
        </button>
      </div>

      <ReactMarkdown components={{ a: ExternalLink }}>
        {linkCitations(report, citations)}
      </ReactMarkdown>

      {citations.length > 0 && (
        <section className="sources">
          <h2>Sources</h2>
          <ol>
            {citations.map((c) => (
              <li key={c.id} value={c.id}>
                <a href={c.url} target="_blank" rel="noopener noreferrer">
                  {c.title || c.url}
                </a>
                <span className="host">{new URL(c.url).hostname}</span>
              </li>
            ))}
          </ol>
        </section>
      )}
    </article>
  );
}
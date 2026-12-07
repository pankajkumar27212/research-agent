"""Evaluation harness: runs the research graph on a fixed question set.

Usage (from backend/):
    python run_eval.py --limit 3          # quick check
    python run_eval.py                    # full run
    python run_eval.py --pause 60         # slower pacing if you hit rate limits

Outputs (in eval_results/):
    results.json   raw per-question data and summary
    results.md     summary table you can paste into the README
    audit.md       random sample of claims for you to check by hand
"""
from dotenv import load_dotenv
load_dotenv()   # before LangChain imports

import argparse
import json
import random
import statistics
import sys
import time
import uuid
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from app.agent.graph import graph
from app.rag.vectorstore import drop_store

OUT_DIR = Path("eval_results")


def run_one(question: str) -> dict:
    collection = f"eval-{uuid.uuid4().hex[:8]}"
    final: dict = {}
    rewrites = 0
    row = {"question": question, "error": None}
    t0 = time.time()
    try:
        for event in graph.stream({"query": question, "collection": collection}, stream_mode="updates"):
            for node, update in event.items():
                final.update(update or {})
                if node == "rewrite":
                    rewrites += 1
    except Exception as e:
        row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    finally:
        drop_store(collection)

    v = final.get("verification") or {}
    row.update({
        "seconds": round(time.time() - t0, 1),
        "rewrites": rewrites,
        "relevant_chunks": len(final.get("relevant_chunks", [])),
        "sources": len(final.get("citations", [])),
        "checked": v.get("checked", 0),
        "supported": v.get("supported", 0),
        "partial": v.get("partial", 0),
        "unsupported": v.get("unsupported", 0),
        "removed": v.get("removed", 0),
        "verify_skipped": bool(v.get("skipped", False)),
        "claims": v.get("claims", []),
        "urls": {str(c["id"]): c["url"] for c in final.get("citations", [])},
    })
    return row


def pct(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def summarize(rows: list[dict]) -> dict:
    ok = [r for r in rows if not r["error"]]
    judged = [r for r in ok if r["checked"] > 0]
    checked = sum(r["checked"] for r in judged)
    supported = sum(r["supported"] for r in judged)
    partial = sum(r["partial"] for r in judged)
    removed = sum(r["removed"] for r in judged)
    secs = [r["seconds"] for r in ok]
    normal = [s for s in secs if s < 300]      # runs over 5 minutes were stalled by quota waits
    return {
        "questions": len(rows),
        "errors": len(rows) - len(ok),
        "verified_runs": len(judged),
        "claims_checked": checked,
        "claims_supported": supported,
        "claims_partial": partial,
        "claims_removed": removed,
        "faithfulness_draft": supported / checked if checked else None,
        "supported_or_partial": (supported + partial) / checked if checked else None,
        "median_seconds": statistics.median(normal) if normal else None,
        "p90_seconds": sorted(normal)[int(0.9 * (len(normal) - 1))] if normal else None,
        "max_seconds": max(normal) if normal else None,
        "stalled_runs": len(secs) - len(normal),
        "retry_rate": sum(1 for r in ok if r["rewrites"] > 0) / len(ok) if ok else None,
        "avg_sources": round(statistics.mean(r["sources"] for r in ok), 1) if ok else None,
    }


def write_audit(rows: list[dict], n: int, seed: int = 42) -> None:
    """Random sample of claims so you can check the verifier's verdicts yourself."""
    pool = [(r["question"], c, r.get("urls", {})) for r in rows for c in r.get("claims", [])]
    random.Random(seed).shuffle(pool)
    sample = pool[:n]
    lines = [
        "# Manual audit sample",
        "",
        "For each claim: open the source URL(s), decide whether the page supports the claim, "
        "and fill in **Your verdict** (supported / partial / unsupported). "
        "Then count how often you agree with the verifier.",
        "",
    ]
    for i, (q, c, urls) in enumerate(sample, 1):
        links = ", ".join(urls.get(str(s), f"[{s}]") for s in c["source_ids"])
        lines += [
            f"## {i}. {q}",
            f"- **Claim:** {c['text']}",
            f"- **Sources:** {links}",
            f"- **Verifier verdict:** {c['verdict']} ({c['reason']})",
            "- **Your verdict:** ______",
            "",
        ]
    (OUT_DIR / "audit.md").write_text("\n".join(lines), encoding="utf-8")


def write_outputs(rows: list[dict], s: dict, audit_size: int) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "results.json").write_text(
        json.dumps({"summary": s, "runs": rows}, indent=2), encoding="utf-8"
    )

    md = [
        "# Evaluation results",
        "",
        f"- Questions: {s['questions']} ({s['errors']} failed, {s['verified_runs']} verified)",
        f"- Claims checked: {s['claims_checked']}",
        f"- Fully supported: {pct(s['faithfulness_draft'])} of claims in the draft report",
        f"- Fully or partly supported: {pct(s['supported_or_partial'])}",
        f"- Unsupported claims removed: {s['claims_removed']}",
            f"- Median latency: {s['median_seconds']}s (p90 {s['p90_seconds']}s, max {s['max_seconds']}s); {s['stalled_runs']} run(s) over 300s excluded as quota stalls",
        f"- Runs that needed a query rewrite: {pct(s['retry_rate'])}",
        f"- Average sources per report: {s['avg_sources']}",
        "",
        "| # | Question | Time | Rewrites | Sources | Claims | Fully supported |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, 1):
        q = r["question"] if len(r["question"]) <= 60 else r["question"][:57] + "..."
        if r["error"]:
            md.append(f"| {i} | {q} | failed | | | | |")
        else:
            share = pct(r["supported"] / r["checked"]) if r["checked"] else "n/a"
            md.append(f"| {i} | {q} | {r['seconds']}s | {r['rewrites']} | {r['sources']} | {r['checked']} | {share} |")
    (OUT_DIR / "results.md").write_text("\n".join(md), encoding="utf-8")
    write_audit(rows, audit_size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default="eval_questions.json")
    ap.add_argument("--limit", type=int, default=None, help="run only the first N questions")
    ap.add_argument("--pause", type=int, default=30, help="seconds between questions (free-tier quotas)")
    ap.add_argument("--audit-size", type=int, default=15, help="claims to export for manual checking")
    ap.add_argument("--resume", action="store_true",
                    help="keep finished questions from eval_results/results.json and run only the rest")
    args = ap.parse_args()

    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    if args.limit:
        questions = questions[: args.limit]

    rows: list[dict] = []
    saved = OUT_DIR / "results.json"
    if args.resume and saved.exists():
        old = json.loads(saved.read_text(encoding="utf-8"))["runs"]
        rows = [r for r in old if not r["error"] and r["question"] in questions]
        print(f"Resuming: {len(rows)} finished questions kept")

    done = {r["question"] for r in rows}
    todo = [q for q in questions if q not in done]

    for i, q in enumerate(todo, 1):
        print(f"\n[{len(rows) + 1}/{len(questions)}] {q}")
        row = run_one(q)
        if row["error"]:
            print(f"  FAILED: {row['error']}")
            if "EmbeddingQuotaError" in row["error"]:
                print("\nEmbedding quota exhausted. Stopping. Rerun later with --resume.")
                break
        rows.append(row)
        if not row["error"]:
            print(f"  {row['seconds']}s | rewrites={row['rewrites']} | sources={row['sources']} | "
                  f"supported {row['supported']}/{row['checked']}")
        write_outputs(rows, summarize(rows), args.audit_size)
        if i < len(todo):
            time.sleep(args.pause)

    s = summarize(rows)
    print("\n=== Summary ===")
    for k, v in s.items():
        print(f"{k}: {v}")
    print(f"\nSaved to {OUT_DIR}/ (results.json, results.md, audit.md)")
    
if __name__ == "__main__":
    main()
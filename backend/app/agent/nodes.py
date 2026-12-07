import re
from collections import Counter
from typing import Literal
from concurrent.futures import ThreadPoolExecutor

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agent import prompts
from app.agent.llm import get_llm
from app.agent.state import ResearchState
from app.rag.chunker import chunk_documents
from app.rag.loader import load_documents
from app.rag.retriever import retrieve
from app.rag.vectorstore import add_chunks
from app.cache import TTLCache
from app.cache import cancelled_runs

_plan_cache = TTLCache(max_items=100, ttl=6 * 3600)
_rewrite_cache = TTLCache(max_items=200, ttl=6 * 3600)
MIN_RELEVANT = 4   # enough evidence to write a report
MAX_RETRIES = 2
TOP_K = 3


class Queries(BaseModel):
    sub_questions: list[str] = Field(description="Focused web search queries")


class Grades(BaseModel):
    relevant_ids: list[int] = Field(description="Ids of relevant chunks")

def _as_text(content) -> str:
    """Normalize LLM output: Gemini returns a list of blocks, others return a str."""
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "".join(parts)

def plan(state: ResearchState) -> dict:
    key = state["query"].strip().lower()
    hit, subs = _plan_cache.get(key)
    if not hit:
        llm = get_llm().with_structured_output(Queries)
        out = llm.invoke([
            SystemMessage(content=prompts.PLAN_SYSTEM),
            HumanMessage(content=state["query"]),
        ])
        subs = out.sub_questions[:4]
        _plan_cache.set(key, subs)
    return {
        "sub_questions": subs,
        "retry_count": 0,
        "seen_urls": [],
        "relevant_chunks": [],
    }

def _safe_load(q: str) -> list[dict]:
    try:
        return load_documents(q, max_results=2)
    except Exception as e:
        print(f"[search] query failed ({type(e).__name__}): {q}")
        return []

    
def search(state: ResearchState) -> dict:
    if state["collection"] in cancelled_runs:
        return {}
    seen = set(state.get("seen_urls", []))
    new_docs = []

    # run all sub-question searches in parallel, 2 pages each
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = ex.map(_safe_load, state["sub_questions"])
        for docs in results:
            for d in docs:
                if d["url"] not in seen:        # skip pages already fetched
                    seen.add(d["url"])
                    new_docs.append(d)

    chunks = chunk_documents(new_docs)
    if chunks:
        add_chunks(state["collection"], chunks)

    print(f"[search] {len(new_docs)} new pages -> {len(chunks)} chunks")
    return {"seen_urls": list(seen)}

def grade(state: ResearchState) -> dict:
    pool = {c["text"]: c for c in state.get("relevant_chunks", [])}  # keep earlier winners

    candidates: dict[str, dict] = {}
    for q in state["sub_questions"]:
        for c in retrieve(state["collection"], q, k=TOP_K):
            if c["text"] not in pool:
                candidates[c["text"]] = c
    cands = list(candidates.values())

    if cands:
        listing = "\n\n".join(f"[{i}] {c['text'][:400]}" for i, c in enumerate(cands))
        llm = get_llm().with_structured_output(Grades)
        out = llm.invoke([
            SystemMessage(content=prompts.GRADE_SYSTEM),
            HumanMessage(content=f"Research question: {state['query']}\n\nChunks:\n{listing}"),
        ])
        keep = set(out.relevant_ids)
        for i, c in enumerate(cands):
            if i in keep:
                pool[c["text"]] = c

    return {"relevant_chunks": list(pool.values())}


def route_after_grade(state: ResearchState) -> str:
    enough = len(state["relevant_chunks"]) >= MIN_RELEVANT
    out_of_retries = state.get("retry_count", 0) >= MAX_RETRIES
    return "synthesize" if enough or out_of_retries else "rewrite"


def rewrite(state: ResearchState) -> dict:
    key = (state["query"].strip().lower(), tuple(state["sub_questions"]))
    hit, subs = _rewrite_cache.get(key)
    if not hit:
        titles = sorted({c["title"] for c in state["relevant_chunks"] if c.get("title")})
        msg = (
            f"Original question: {state['query']}\n"
            f"Queries already tried: {state['sub_questions']}\n"
            f"Sources found so far: {titles or 'none'}"
        )
        llm = get_llm().with_structured_output(Queries)
        out = llm.invoke([SystemMessage(content=prompts.REWRITE_SYSTEM), HumanMessage(content=msg)])
        subs = out.sub_questions[:3]
        _rewrite_cache.set(key, subs)
    return {
        "sub_questions": subs,
        "retry_count": state.get("retry_count", 0) + 1,
    }


def synthesize(state: ResearchState) -> dict:
    chunks = state.get("relevant_chunks", [])
    if not chunks:
        return {
            "report": "# No results\n\nI could not find relevant sources for this question. Try rephrasing it.",
            "citations": [],
        }

    # number each unique source; the chunk's URL metadata drives the citations
    source_ids: dict[str, dict] = {}
    for c in chunks:
        if c["url"] not in source_ids:
            source_ids[c["url"]] = {"id": len(source_ids) + 1, "title": c["title"], "url": c["url"]}

    context = "\n\n".join(
        f"[{source_ids[c['url']]['id']}] ({c['title']})\n{c['text']}" for c in chunks
    )
    llm = get_llm()
    resp = llm.invoke([
        SystemMessage(content=prompts.SYNTH_SYSTEM),
        HumanMessage(content=f"Question: {state['query']}\n\nSources:\n{context}"),
    ])
    report = _as_text(resp.content)
    used = {int(n) for n in re.findall(r"\[(\d+)\]", report)}
    citations = [s for s in source_ids.values() if s["id"] in used]
    return {"report": report, "citations": citations}

# ---------------------------------------------------------------- verification

BATCH_CLAIMS = 12
REMOVE_UNSUPPORTED = True   # False = keep everything and only report the verdicts

CITE = re.compile(r"\[(\d+)\]")
BULLET = re.compile(r"^(\s*(?:[*\-+]|\d+\.)\s+)")
# split into sentences, but never between a sentence and its trailing [n] marker
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?!\[\d)|(?<=\])\s+(?=[A-Z])")


class ClaimVerdict(BaseModel):
    claim_id: int = Field(description="Id of the claim being judged")
    verdict: Literal["supported", "partial", "unsupported"]
    reason: str = Field(description="One short sentence explaining the verdict")


class Verdicts(BaseModel):
    verdicts: list[ClaimVerdict]


def _extract_claims(report: str) -> list[dict]:
    """Every sentence that carries at least one [n] citation."""
    claims = []
    for li, line in enumerate(report.split("\n")):
        s = line.strip()
        if not s or s.startswith("#") or set(s) <= set("-*_ "):
            continue
        body = BULLET.sub("", line, count=1)
        for si, sent in enumerate(SENT_SPLIT.split(body)):
            ids = sorted({int(n) for n in CITE.findall(sent)})
            if ids:
                claims.append({
                    "id": len(claims), "line": li, "sent": si,
                    "text": sent.strip(), "source_ids": ids,
                })
    return claims


def _remove_claims(report: str, bad: set[tuple[int, int]]) -> str:
    """Drop the (line, sentence) positions in `bad`, keeping everything else intact."""
    out = []
    for li, line in enumerate(report.split("\n")):
        m = BULLET.match(line)
        prefix = m.group(1) if m else ""
        sents = SENT_SPLIT.split(line[len(prefix):])
        kept = [s for si, s in enumerate(sents) if (li, si) not in bad]
        if len(kept) == len(sents):
            out.append(line)                       # untouched
        elif kept:
            out.append(prefix + " ".join(kept))    # some sentences removed
        # else: every sentence was removed, so drop the line
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


def _evidence(chunks: list[dict], citations: list[dict]) -> dict[int, str]:
    """citation id -> the passages that were given to the writer for that source."""
    by_url: dict[str, list[str]] = {}
    for ch in chunks:
        by_url.setdefault(ch["url"], []).append(ch["text"])
    return {
        c["id"]: "\n---\n".join(by_url.get(c["url"], []))[:4000]
        for c in citations
    }


def _skipped(draft: str, why: str) -> dict:
    return {"draft_report": draft,
            "verification": {"skipped": True, "reason": why, "checked": 0}}

ENABLE_VERIFY = True
def verify(state: ResearchState) -> dict:
    if not ENABLE_VERIFY:
        return _skipped(state.get("report", ""), "disabled")
    draft = state.get("report", "")
    citations = state.get("citations", [])
    claims = _extract_claims(draft)
    if not claims or not citations:
        return _skipped(draft, "no cited claims to check")

    evidence = _evidence(state.get("relevant_chunks", []), citations)
    verdicts: dict[int, tuple[str, str]] = {}

    # claims citing only sources that do not exist are unsupported without asking the LLM
    to_judge = []
    for c in claims:
        known = [i for i in c["source_ids"] if i in evidence]
        if not known:
            verdicts[c["id"]] = ("unsupported", "Cites a source that was not provided.")
        else:
            c["known"] = known
            to_judge.append(c)

    llm = get_llm().with_structured_output(Verdicts)
    try:
        for i in range(0, len(to_judge), BATCH_CLAIMS):
            batch = to_judge[i : i + BATCH_CLAIMS]
            ids = sorted({s for c in batch for s in c["known"]})
            sources = "\n\n".join(f"[Source {s}]\n{evidence[s]}" for s in ids)
            listing = "\n".join(f"[claim {c['id']}] {c['text']}" for c in batch)
            out = llm.invoke([
                SystemMessage(content=prompts.VERIFY_SYSTEM),
                HumanMessage(content=f"Sources:\n{sources}\n\nClaims:\n{listing}"),
            ])
            for v in out.verdicts:
                verdicts[v.claim_id] = (v.verdict, v.reason)
    except Exception as e:                         # fail open: never lose the report
        print(f"[verify] skipped: {e}")
        return _skipped(draft, "verifier unavailable")

    judged = [c for c in claims if c["id"] in verdicts]
    counts = Counter(verdicts[c["id"]][0] for c in judged)
    bad = {(c["line"], c["sent"]) for c in judged if verdicts[c["id"]][0] == "unsupported"}

    final, removed = draft, 0
    if REMOVE_UNSUPPORTED and bad and len(bad) < len(claims):   # never empty the report
        final, removed = _remove_claims(draft, bad), len(bad)

    used = {int(n) for n in CITE.findall(final)}
    new_citations = [c for c in citations if c["id"] in used]

    print(f"[verify] {counts['supported']}/{len(judged)} supported, "
          f"{counts['partial']} partial, {removed} removed")

    return {
        "draft_report": draft,
        "report": final,
        "citations": new_citations,
        "verification": {
            "checked": len(judged),
            "supported": counts["supported"],
            "partial": counts["partial"],
            "unsupported": counts["unsupported"],
            "removed": removed,
            "claims": [
                {
                    "text": c["text"],
                    "verdict": verdicts[c["id"]][0],
                    "reason": verdicts[c["id"]][1],
                    "source_ids": c["source_ids"],
                    "removed": bool(removed) and (c["line"], c["sent"]) in bad,
                }
                for c in judged
            ],
        },
    }
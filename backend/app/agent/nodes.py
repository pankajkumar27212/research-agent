import re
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

MIN_RELEVANT = 4   # enough evidence to write a report
MAX_RETRIES = 2
TOP_K = 4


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
    llm = get_llm().with_structured_output(Queries)
    out = llm.invoke([SystemMessage(content=prompts.PLAN_SYSTEM), HumanMessage(content=state["query"])])
    return {
        "sub_questions": out.sub_questions[:4],
        "retry_count": 0,
        "seen_urls": [],
        "relevant_chunks": [],
    }


def search(state: ResearchState) -> dict:
    seen = set(state.get("seen_urls", []))
    new_docs = []

    # run all sub-question searches in parallel, 2 pages each
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = ex.map(
            lambda q: load_documents(q, max_results=2),
            state["sub_questions"],
        )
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
        listing = "\n\n".join(f"[{i}] {c['text'][:600]}" for i, c in enumerate(cands))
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
    titles = sorted({c["title"] for c in state["relevant_chunks"] if c.get("title")})
    msg = (
        f"Original question: {state['query']}\n"
        f"Queries already tried: {state['sub_questions']}\n"
        f"Sources found so far: {titles or 'none'}"
    )
    llm = get_llm().with_structured_output(Queries)
    out = llm.invoke([SystemMessage(content=prompts.REWRITE_SYSTEM), HumanMessage(content=msg)])
    return {
        "sub_questions": out.sub_questions[:3],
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
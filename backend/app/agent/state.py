from typing import TypedDict

class ResearchState(TypedDict, total=False):
    query: str
    collection: str
    sub_questions: list[str]
    seen_urls: list[str]
    relevant_chunks: list[dict]
    retry_count: int
    report: str
    citations: list[dict]
    draft_report: str      # report before verification
    verification: dict     # score and per-claim verdicts
from typing import TypedDict

class ResearchState(TypedDict, total=False):
    query: str
    collection: str            # vector store id for this run
    sub_questions: list[str]   # current search queries
    seen_urls: list[str]       # avoids re-fetching pages on retry
    relevant_chunks: list[dict]
    retry_count: int
    report: str
    citations: list[dict]
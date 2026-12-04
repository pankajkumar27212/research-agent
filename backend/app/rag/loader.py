import httpx
import trafilatura
from tavily import TavilyClient
from app.config import settings

_tavily = TavilyClient(api_key=settings.tavily_api_key)

def search_web(query: str, max_results: int = 5) -> list[dict]:
    res = _tavily.search(query, max_results=max_results)
    return [
        {"url": r["url"], "title": r.get("title", ""), "snippet": r.get("content", "")}
        for r in res["results"]
    ]

def fetch_page(url: str, timeout: int = 10) -> str | None:
    try:
        r = httpx.get(
            url,
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (research-agent)"},
        )
        r.raise_for_status()
    except httpx.HTTPError:
        return None
    return trafilatura.extract(r.text, include_comments=False)

MAX_CHARS = 8000

def load_documents(query: str, max_results: int = 5) -> list[dict]:
    docs = []
    for hit in search_web(query, max_results):
        text = fetch_page(hit["url"]) or hit["snippet"]
        if text and len(text) > 50:
            docs.append({"url": hit["url"], "title": hit["title"], "text": text[:MAX_CHARS]})
    return docs
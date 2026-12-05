from concurrent.futures import ThreadPoolExecutor

import httpx
import trafilatura
from tavily import TavilyClient

from app.cache import TTLCache
from app.config import settings

_tavily = TavilyClient(api_key=settings.tavily_api_key)

_search_cache = TTLCache(max_items=200, ttl=3600)        # 1 hour
_page_cache = TTLCache(max_items=500, ttl=6 * 3600)      # 6 hours

MAX_CHARS = 8000


def search_web(query: str, max_results: int = 5) -> list[dict]:
    key = (query.strip().lower(), max_results)
    hit, cached = _search_cache.get(key)
    if hit:
        return cached

    res = _tavily.search(query, max_results=max_results)
    results = [
        {
            "url": r["url"].split("#")[0],
            "title": r.get("title", ""),
            "snippet": r.get("content", ""),
        }
        for r in res["results"]
    ]
    _search_cache.set(key, results)
    return results


def fetch_page(url: str, timeout: int = 6) -> str | None:
    hit, cached = _page_cache.get(url)
    if hit:
        return cached                      # also caches failures, so dead pages are not retried

    text = None
    try:
        r = httpx.get(
            url,
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (research-agent)"},
        )
        r.raise_for_status()
        text = trafilatura.extract(r.text, include_comments=False)
    except httpx.HTTPError:
        text = None
    _page_cache.set(url, text)
    return text


def load_documents(query: str, max_results: int = 5) -> list[dict]:
    hits = search_web(query, max_results)

    def one(hit):
        text = fetch_page(hit["url"]) or hit["snippet"]
        if text and len(text) > 50:
            return {"url": hit["url"], "title": hit["title"], "text": text[:MAX_CHARS]}
        return None

    if not hits:
        return []
    with ThreadPoolExecutor(max_workers=len(hits)) as ex:
        return [d for d in ex.map(one, hits) if d]
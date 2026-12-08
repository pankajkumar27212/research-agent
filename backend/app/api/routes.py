import asyncio
import json
import logging
import time
import uuid
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app.agent.graph import graph
from app.config import settings
from app.rag.vectorstore import drop_store
from app.schemas import ResearchCreated, ResearchRequest

log = logging.getLogger("research")
router = APIRouter(prefix="/research", tags=["research"])

RUN_TIMEOUT = 180      # seconds allowed per run
MAX_CONCURRENT = 3     # runs at once, protects free-tier quotas
PENDING_TTL = 60       # seconds a created run waits for its stream to open

_pending: dict[str, tuple[str, float]] = {}   # run_id -> (query, created_at)
_active = 0
_ip_hits: dict[str, deque] = defaultdict(deque)
_daily = {"day": "", "count": 0}


def _client_ip(request: Request) -> str:
    # behind Render's proxy the real client is the first X-Forwarded-For entry
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_limits(ip: str) -> None:
    now = time.time()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if _daily["day"] != today:
        _daily.update(day=today, count=0)
    if _daily["count"] >= settings.max_runs_per_day:
        raise HTTPException(429, "The demo's daily limit has been reached. Please try again tomorrow.")

    hits = _ip_hits[ip]
    while hits and now - hits[0] > 3600:
        hits.popleft()
    if len(hits) >= settings.max_runs_per_ip_per_hour:
        raise HTTPException(
            429,
            f"Demo limit: {settings.max_runs_per_ip_per_hour} research runs per hour. Please try again later.",
        )
    hits.append(now)
    _daily["count"] += 1


def _purge_pending() -> None:
    now = time.time()
    for rid in [r for r, (_, ts) in _pending.items() if now - ts > PENDING_TTL]:
        _pending.pop(rid, None)


def _friendly(exc: Exception) -> str:
    low = f"{type(exc).__name__} {exc}".lower()
    if any(k in low for k in ("429", "resource_exhausted", "rate limit", "quota")):
        return "The AI service rate limit was reached. Wait a minute and try again."
    if any(k in low for k in ("api key", "api_key", "401", "403", "permission", "unauthenticated")):
        return "The server's API key was rejected. Check the keys in backend/.env."
    if any(k in low for k in ("timeout", "timed out", "connection")):
        return "A network request timed out. Please try again."
    return "Something went wrong while researching. Please try again."


def _detail(node: str, update: dict) -> dict:
    update = update or {}
    if node in ("plan", "rewrite"):
        return {"sub_questions": update.get("sub_questions", []),
                "retry_count": update.get("retry_count", 0)}
    if node == "search":
        return {"pages_seen": len(update.get("seen_urls", []))}
    if node == "grade":
        return {"relevant_chunks": len(update.get("relevant_chunks", []))}
    if node == "verify":
        v = update.get("verification", {})
        return {"checked": v.get("checked", 0), "supported": v.get("supported", 0),
                "removed": v.get("removed", 0), "skipped": v.get("skipped", False)}
    return {}


@router.post("", response_model=ResearchCreated)
def create_run(req: ResearchRequest, request: Request):
    _purge_pending()
    if _active + len(_pending) >= MAX_CONCURRENT:
        raise HTTPException(
            status_code=429,
            detail="The server is busy with other research runs. Try again in a moment.",
        )
    _check_limits(_client_ip(request))
    run_id = uuid.uuid4().hex[:12]
    _pending[run_id] = (req.query, time.time())
    return {"run_id": run_id}


@router.get("/{run_id}/stream")
async def stream_run(run_id: str):
    item = _pending.pop(run_id, None)   # pop: a reconnect cannot start a second run
    if item is None:
        raise HTTPException(status_code=404, detail="Unknown or already started run")
    query = item[0]

    async def events():
        global _active
        _active += 1
        final: dict = {}
        t0 = last = time.time()
        try:
            async with asyncio.timeout(RUN_TIMEOUT):
                async for event in graph.astream(
                    {"query": query, "collection": run_id}, stream_mode="updates"
                ):
                    for node, update in event.items():
                        final.update(update or {})
                        now = time.time()
                        print(f"[timing] {node}: {now - last:.1f}s")
                        last = now
                        yield {"event": "step",
                               "data": json.dumps({"node": node, **_detail(node, update)})}
            print(f"[timing] total: {time.time() - t0:.1f}s")
            yield {"event": "done",
                   "data": json.dumps({"report": final.get("report", ""),
                                       "citations": final.get("citations", []),
                                       "verification": final.get("verification")})}
        except TimeoutError:
            msg = f"The run took longer than {RUN_TIMEOUT} seconds and was stopped. Try a narrower question."
            yield {"event": "error", "data": json.dumps({"message": msg})}
        except Exception as e:
            log.exception("research run %s failed", run_id)
            yield {"event": "error", "data": json.dumps({"message": _friendly(e)})}
        finally:
            _active -= 1
            drop_store(run_id)   # also runs when the browser cancels or disconnects

    return EventSourceResponse(events())
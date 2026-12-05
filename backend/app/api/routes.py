import json
import uuid
import time

from fastapi import APIRouter, HTTPException
from sse_starlette.sse import EventSourceResponse

from app.agent.graph import graph
from app.rag.vectorstore import drop_store
from app.schemas import ResearchCreated, ResearchRequest

router = APIRouter(prefix="/research", tags=["research"])

# run_id -> query, waiting to be streamed (in-memory; use Redis if you scale out)
_pending: dict[str, str] = {}


def _detail(node: str, update: dict) -> dict:
    """Small, UI-friendly summary of each node's output."""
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
def create_run(req: ResearchRequest):
    run_id = uuid.uuid4().hex[:12]
    _pending[run_id] = req.query
    return {"run_id": run_id}


@router.get("/{run_id}/stream")
async def stream_run(run_id: str):
    query = _pending.pop(run_id, None)   # pop: a reconnect can't start a second run
    if query is None:
        raise HTTPException(status_code=404, detail="Unknown or already started run")

    async def events():
        final: dict = {}
        t0 = last = time.time()
        try:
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
        except Exception as e:
            yield {"event": "error", "data": json.dumps({"message": str(e)})}
        finally:
            drop_store(run_id)
    return EventSourceResponse(events())
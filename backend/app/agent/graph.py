from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from app.agent.nodes import grade, plan, rewrite, route_after_grade, search, synthesize, verify
from app.agent.state import ResearchState
from app.rag.embeddings import EmbeddingQuotaError

_TRANSIENT = (
    "429", "502", "503", "504",
    "resource_exhausted", "rate limit", "quota",
    "unavailable", "overloaded", "temporarily",
    "timeout", "timed out",
    "connection reset", "connection error", "connection aborted",
    "connectionerror", "connecterror", "remotedisconnected",
    "remote end closed", "remoteprotocolerror", "readerror",
)



def is_transient(exc: Exception) -> bool:
    if isinstance(exc, EmbeddingQuotaError):
        return False
    text = f"{type(exc).__name__} {exc}".lower()
    return any(k in text for k in _TRANSIENT)


retry = RetryPolicy(
    max_attempts=3,
    initial_interval=2.0,
    backoff_factor=2.0,
    max_interval=20.0,
    retry_on=is_transient,
)


def build_graph():
    g = StateGraph(ResearchState)
    g.add_node("plan", plan, retry_policy=retry)
    g.add_node("search", search, retry_policy=retry)
    g.add_node("grade", grade, retry_policy=retry)
    g.add_node("rewrite", rewrite, retry_policy=retry)
    g.add_node("synthesize", synthesize, retry_policy=retry)
    g.add_node("verify", verify, retry_policy=retry)

    g.add_edge(START, "plan")
    g.add_edge("plan", "search")
    g.add_edge("search", "grade")
    g.add_conditional_edges("grade", route_after_grade, {"synthesize": "synthesize", "rewrite": "rewrite"})
    g.add_edge("rewrite", "search")
    g.add_edge("synthesize", "verify")
    g.add_edge("verify", END)
    return g.compile()


graph = build_graph()
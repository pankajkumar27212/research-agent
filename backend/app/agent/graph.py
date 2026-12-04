from langgraph.graph import END, START, StateGraph

from app.agent.nodes import grade, plan, rewrite, route_after_grade, search, synthesize
from app.agent.state import ResearchState

def build_graph():
    g = StateGraph(ResearchState)
    g.add_node("plan", plan)
    g.add_node("search", search)
    g.add_node("grade", grade)
    g.add_node("rewrite", rewrite)
    g.add_node("synthesize", synthesize)

    g.add_edge(START, "plan")
    g.add_edge("plan", "search")
    g.add_edge("search", "grade")
    g.add_conditional_edges("grade", route_after_grade, {"synthesize": "synthesize", "rewrite": "rewrite"})
    g.add_edge("rewrite", "search")      # the retry loop
    g.add_edge("synthesize", END)
    return g.compile()

graph = build_graph()
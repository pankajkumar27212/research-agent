from dotenv import load_dotenv
load_dotenv()   # must run before LangChain imports so LangSmith tracing turns on

import sys
import uuid

sys.stdout.reconfigure(encoding="utf-8")   # avoids Windows console unicode errors

from app.agent.graph import graph
from app.rag.vectorstore import drop_store

query = "What are the main differences between LangGraph and LangChain, and when should I use each?"
collection = f"run-{uuid.uuid4().hex[:8]}"

final = {}
for event in graph.stream({"query": query, "collection": collection}, stream_mode="updates"):
    for node, update in event.items():
        final.update(update)
        extra = ""
        if node in ("plan", "rewrite"):
            extra = f" -> {update['sub_questions']}"
        elif node == "grade":
            extra = f" -> {len(update['relevant_chunks'])} relevant chunks"
        print(f"[{node}]{extra}")

print("\n" + final["report"])
print("\nSources:")
for c in final["citations"]:
    print(f"[{c['id']}] {c['title']} - {c['url']}")
v = final.get("verification", {})
print(f"\nVerification: {v.get('supported')}/{v.get('checked')} supported, "
      f"{v.get('partial')} partial, {v.get('removed')} removed")
for c in v.get("claims", []):
    if c["verdict"] != "supported":
        print(f"  [{c['verdict']}] {c['text'][:90]}... -> {c['reason']}")
drop_store(collection)
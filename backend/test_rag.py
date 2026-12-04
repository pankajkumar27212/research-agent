import uuid
from app.rag.loader import load_documents
from app.rag.chunker import chunk_documents
from app.rag.vectorstore import add_chunks
from app.rag.retriever import retrieve

query = "How does LangGraph differ from LangChain?"
collection = f"test-{uuid.uuid4().hex[:8]}"

docs = load_documents(query, max_results=4)
print(f"Loaded {len(docs)} docs")

chunks = chunk_documents(docs)
print(f"Made {len(chunks)} chunks")

add_chunks(collection, chunks)

for r in retrieve(collection, query, k=3):
    print(f"\n[{r['score']}] {r['title']}\n{r['url']}\n{r['text'][:200]}...")
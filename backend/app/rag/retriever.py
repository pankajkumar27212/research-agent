from app.rag.vectorstore import get_store

def retrieve(collection: str, question: str, k: int = 5) -> list[dict]:
    store = get_store(collection)
    results = store.similarity_search_with_score(question, k=k)
    return [
        {
            "text": doc.page_content,
            "url": doc.metadata.get("url"),
            "title": doc.metadata.get("title"),
            "score": round(float(score), 3),   # cosine similarity, higher = more relevant
        }
        for doc, score in results
    ]
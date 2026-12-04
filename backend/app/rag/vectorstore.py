from langchain_core.vectorstores import InMemoryVectorStore
from app.rag.embeddings import GeminiEmbeddings

_embeddings = GeminiEmbeddings()

_stores: dict[str, InMemoryVectorStore] = {}

def get_store(collection: str) -> InMemoryVectorStore:
    if collection not in _stores:
        _stores[collection] = InMemoryVectorStore(_embeddings)
    return _stores[collection]

def add_chunks(collection: str, chunks) -> InMemoryVectorStore:
    store = get_store(collection)
    store.add_documents(chunks)
    return store

def drop_store(collection: str) -> None:
    _stores.pop(collection, None)
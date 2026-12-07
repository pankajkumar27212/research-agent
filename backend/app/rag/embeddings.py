import hashlib
import math
import time

import httpx
from langchain_core.embeddings import Embeddings

from app.cache import TTLCache
from app.config import settings

_BASE = "https://generativelanguage.googleapis.com/v1beta"
BATCH = 50
MAX_ATTEMPTS = 6

_vec_cache = TTLCache(max_items=5000, ttl=24 * 3600)


def _normalize(vec: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / n for x in vec]

class EmbeddingQuotaError(RuntimeError):
    """The embedding quota is still exhausted after all backoff attempts."""
    
class GeminiEmbeddings(Embeddings):
    def __init__(self, model: str = settings.embedding_model, dim: int = settings.embedding_dim):
        self.model = model
        self.dim = dim

    def _key(self, text: str, task_type: str):
        return (self.model, self.dim, task_type, hashlib.sha1(text.encode("utf-8")).hexdigest())

    def _post_with_backoff(self, body: dict) -> dict:
        for attempt in range(MAX_ATTEMPTS):
            r = httpx.post(
                f"{_BASE}/models/{self.model}:batchEmbedContents",
                headers={"x-goog-api-key": settings.gemini_api_key},
                json=body,
                timeout=60,
            )
            if r.status_code == 429:
                retry_after = r.headers.get("retry-after")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else min(65, 15 * (attempt + 1))
                print(f"[embeddings] rate limited, waiting {wait:.0f}s (attempt {attempt + 1}/{MAX_ATTEMPTS})")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json()
        raise EmbeddingQuotaError("Embedding quota exhausted. Wait and try again later.")

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        results: list = [None] * len(texts)
        missing: list[int] = []

        for i, t in enumerate(texts):
            hit, vec = _vec_cache.get(self._key(t, task_type))
            if hit:
                results[i] = vec
            else:
                missing.append(i)

        if len(texts) > 1:
            print(f"[embeddings] {len(texts) - len(missing)} cached, {len(missing)} new")

        for start in range(0, len(missing), BATCH):
            idxs = missing[start : start + BATCH]
            body = {
                "requests": [
                    {
                        "model": f"models/{self.model}",
                        "content": {"parts": [{"text": texts[i]}]},
                        "taskType": task_type,
                        "outputDimensionality": self.dim,
                    }
                    for i in idxs
                ]
            }
            data = self._post_with_backoff(body)
            for i, emb in zip(idxs, data["embeddings"]):
                vec = _normalize(emb["values"])
                results[i] = vec
                _vec_cache.set(self._key(texts[i], task_type), vec)
            if start + BATCH < len(missing):
                time.sleep(1)

        return results

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]
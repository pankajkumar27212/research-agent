import math
import time
import httpx
from langchain_core.embeddings import Embeddings
from app.config import settings

_BASE = "https://generativelanguage.googleapis.com/v1beta"
BATCH = 50
MAX_ATTEMPTS = 6

def _normalize(vec: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / n for x in vec]

class GeminiEmbeddings(Embeddings):
    def __init__(self, model: str = settings.embedding_model, dim: int = settings.embedding_dim):
        self.model = model
        self.dim = dim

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
        raise RuntimeError("Gemini embeddings: rate limit exceeded after retries")

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            batch = texts[i : i + BATCH]
            body = {
                "requests": [
                    {
                        "model": f"models/{self.model}",
                        "content": {"parts": [{"text": t}]},
                        "taskType": task_type,
                        "outputDimensionality": self.dim,
                    }
                    for t in batch
                ]
            }
            data = self._post_with_backoff(body)
            out.extend(_normalize(e["values"]) for e in data["embeddings"])
            if i + BATCH < len(texts):
                time.sleep(1)          # gentle pacing between batches
        return out

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]
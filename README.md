# VerifyIQ: AI Research Agent

An AI research agent that searches the web, writes a cited report, and then **fact-checks its own answer** against the sources it used. Every claim links to a numbered source, and a verification panel shows which claims were fully supported, partly supported, or removed.

**Live demo:** https://verifyiq-ai.onrender.com

> The demo runs on a free tier, so the first request after a period of inactivity can take up to a minute while the server wakes up. Usage is limited to 2 research runs per hour per visitor.



## Features

- **Multi-step agent** built with LangGraph: plan, search, grade, rewrite (if needed), synthesize, verify
- **Self-correcting retrieval:** if too few relevant passages are found, the agent rewrites its queries and searches again (up to 2 retries)
- **RAG pipeline:** page fetching and cleaning, chunking, embeddings and vector similarity search
- **Source citations:** every chunk carries its URL and title from indexing through to the report, so `[1]`, `[2]` in the text link to real pages
- **Claim verification:** after writing, a fact-checking step judges every cited sentence against the passages it cites (supported, partial or unsupported), removes unsupported sentences, and reports per-claim verdicts in the UI
- **Live progress** over Server-Sent Events, shown as a step-by-step timeline
- **Reliability:** automatic retries with exponential backoff on temporary API errors, layered caching, a per-run timeout and a cancel button
- **Public-demo protection:** per-IP rate limit, daily run cap and a concurrency limit
- **Evaluation harness:** a scripted run over 15 fixed questions that reports faithfulness, latency and retry rate

## Architecture

```mermaid
flowchart LR
    UI[React UI] -- POST /research --> API[FastAPI]
    UI -- GET /research/id/stream --> API
    API --> G

    subgraph G[LangGraph agent]
        direction TB
        P[plan] --> S[search]
        S --> GR[grade]
        GR -- enough evidence --> SY[synthesize]
        GR -- weak evidence --> RW[rewrite]
        RW --> S
        SY --> V[verify]
    end

    S --> T[Tavily search]
    S --> F[Fetch and clean pages]
    F --> C[Chunk]
    C --> E[Embed with Gemini]
    E --> VS[(Vector store)]
    GR --> VS
    P & GR & RW & SY & V --> L[Gemini LLM]
    V --> UI
```

### How a run works

1. **Plan:** the LLM breaks the question into 2 to 4 focused search queries.
2. **Search:** queries run in parallel through Tavily. Pages are fetched, cleaned with `trafilatura`, chunked, embedded and stored in a per-run vector store.
3. **Grade:** the top chunks for each query are retrieved by similarity, then an LLM grader keeps only the passages that directly help answer the question.
4. **Route:** with 4 or more relevant passages the agent continues. Otherwise it goes to **rewrite**, which writes new queries with different wording and loops back to search. After 2 retries it continues with what it has.
5. **Synthesize:** the LLM writes a markdown report using only the numbered sources, citing each claim.
6. **Verify:** every cited sentence is checked against the passages it cites. Unsupported sentences are removed, and the UI shows a verdict for each claim. If the verifier fails, the report is still returned and marked as unverified.

## Evaluation

The agent was run end to end on 15 fixed questions covering ML, databases, APIs and infrastructure (`backend/eval_questions.json`, harness in `backend/run_eval.py`).

| Metric | Result |
|---|---|
| Cited claims checked | 312 |
| Fully supported by the cited sources | 97.4% |
| Fully or partly supported | 99.4% |
| Unsupported claims removed automatically | 2 |
| Median latency | 23.3 s (p90 43.4 s) |
| Runs needing a query rewrite | 20% |
| Average sources per report | 3.9 |

**How it's measured:** an LLM fact-checker judges every cited sentence against the passages it cites. A random sample of 15 claims was also checked by hand against the source pages, and the verifier's verdict matched on all 15 (`docs/audit.md`).

**Limitations of this evaluation:**

- The verifier and the writer are the same model family, so a lenient bias is possible.
- Only cited sentences are checked. Uncited sentences are not verified.
- 15 questions and a 15-claim hand check are a small sample. They show the system works as intended, not a precise accuracy rate.
- Free-tier API limits occasionally stall a run, so the latency figures exclude the one run (of 15) that took over 5 minutes.

Reproduce it from `backend/`:

```bash
python run_eval.py --limit 3     # quick check
python run_eval.py               # full run, writes eval_results/
python run_eval.py --resume      # continue after a quota stall
```

## Tech stack

| Layer | Technology |
|---|---|
| Agent orchestration | LangGraph, LangChain |
| LLM | Google Gemini (`gemini-3.5-flash-lite`) via `langchain-google-genai` |
| Embeddings | Gemini embeddings (`gemini-embedding-001`) through a custom REST client |
| Web search | Tavily API |
| Page extraction | httpx, trafilatura |
| Vector store | LangChain `InMemoryVectorStore` (one isolated store per run) |
| Backend | FastAPI, Server-Sent Events (`sse-starlette`) |
| Frontend | React, Vite, `react-markdown` |
| Hosting | Render (web service and static site) |
| Observability | LangSmith (optional) |

## Project structure

```
research-agent/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app and CORS
│   │   ├── config.py          # settings loaded from environment
│   │   ├── schemas.py         # request/response models
│   │   ├── cache.py           # small TTL + LRU cache
│   │   ├── api/routes.py      # endpoints, rate limits, SSE streaming
│   │   ├── agent/
│   │   │   ├── state.py       # graph state schema
│   │   │   ├── graph.py       # graph wiring, retry policy
│   │   │   ├── nodes.py       # plan, search, grade, rewrite, synthesize, verify
│   │   │   ├── prompts.py
│   │   │   └── llm.py         # LLM factory (swap providers here)
│   │   └── rag/
│   │       ├── loader.py      # search, fetch, clean (cached)
│   │       ├── chunker.py
│   │       ├── embeddings.py  # Gemini embeddings with backoff and cache
│   │       ├── vectorstore.py
│   │       └── retriever.py
│   ├── run_eval.py            # evaluation harness
│   ├── eval_questions.json
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── api.js             # fetch + EventSource client
│       └── components/        # Timeline.jsx, Report.jsx
├── docs/                      # demo GIF, evaluation summary, audit sample
└── README.md
```

## Getting started

### Prerequisites

- Python 3.11+
- Node.js 20+
- A [Tavily](https://tavily.com) API key (free tier is enough)
- A [Gemini](https://aistudio.google.com/apikey) API key (free tier is enough)
- Optional: a [LangSmith](https://smith.langchain.com) key for tracing

### 1. Clone

```bash
git clone https://github.com/pankajkumar27212/research-agent.git
cd research-agent
```

### 2. Backend

```bash
cd backend
python -m venv .venv

# macOS / Linux
source .venv/bin/activate
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Edit `backend/.env` and add your keys:

```env
TAVILY_API_KEY=your_tavily_key
GEMINI_API_KEY=your_gemini_key

# optional tracing
LANGSMITH_TRACING=false
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=research-agent
```

Start the server from `backend/`:

```bash
python -m uvicorn app.main:app --reload --reload-dir app
```

Check it at http://localhost:8000/health. Interactive API docs are at http://localhost:8000/docs.

> Running uvicorn through `python -m` also works on Windows machines whose security policy blocks `uvicorn.exe`.

### 3. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and ask a question. To point the UI at a different backend, set `VITE_API_URL` in `frontend/.env.local`.

### Configuration

All settings are read from environment variables.

| Variable | Default | Purpose |
|---|---|---|
| `TAVILY_API_KEY` | required | Web search |
| `GEMINI_API_KEY` | required | LLM and embeddings |
| `MODEL_NAME` | `gemini-3.5-flash-lite` | Gemini model for all agent steps |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated frontend URLs allowed by CORS |
| `MAX_RUNS_PER_IP_PER_HOUR` | `5` | Per-visitor rate limit |
| `MAX_RUNS_PER_DAY` | `100` | Daily cap across all visitors |

Model names change often. If you get a "model not found" error, set `MODEL_NAME` to one your key can access.

## API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/research` | Body: `{"query": "..."}`. Returns `{"run_id": "..."}` |
| `GET` | `/research/{run_id}/stream` | SSE stream for that run (single use) |
| `GET` | `/health` | Health check |

SSE events:

```
event: step    data: {"node": "plan", "sub_questions": [...], "retry_count": 0}
event: step    data: {"node": "search", "pages_seen": 6}
event: step    data: {"node": "grade", "relevant_chunks": 7}
event: step    data: {"node": "verify", "checked": 24, "supported": 23, "removed": 1}
event: done    data: {"report": "# ...", "citations": [...], "verification": {...}}
event: error   data: {"message": "..."}
```

The flow uses two endpoints because the browser `EventSource` API only supports GET requests, so the query cannot be sent in the stream request itself.

```bash
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d '{"query": "What are the main differences between LangGraph and LangChain?"}'

curl -N http://localhost:8000/research/RUN_ID/stream
```

## Deployment

The live demo runs on Render:

- **Backend:** a Python web service with root directory `backend`, build command `pip install -r requirements.txt`, and start command `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`. It must run a **single worker**, because run ids and caches live in process memory.
- **Frontend:** a static site with root directory `frontend`, build command `npm install && npm run build`, publish directory `dist`, and `VITE_API_URL` set to the backend URL.
- **CORS:** the backend's `ALLOWED_ORIGINS` is set to the frontend URL.
- **Keys:** the deployment uses its own API keys, separate from local development, so they can be revoked independently.

## Design decisions

- **Why grade and loop?** Vector similarity measures how close text is, not whether it answers the question. An LLM grader filters noise before synthesis, and the conditional retry loop lets the agent recover from weak search results instead of failing silently. The retry cap bounds cost and latency.
- **Why a separate verification step?** Writing and checking are separate prompts. A dedicated checker that sees only a claim and its evidence is more reliable than a model grading its own output in one pass. The check targets faithfulness to the retrieved sources, not general world knowledge, which is the right goal for RAG.
- **Graceful degradation:** the verifier fails open (the report is still returned, marked unverified), a safety valve prevents an empty report, and a three-level verdict avoids deleting claims that are merely imprecise.
- **How do citations work?** Each chunk keeps `url` and `title` metadata through indexing, retrieval and grading. The synthesizer numbers the unique sources, the model cites them as `[n]`, and the frontend maps those numbers to links. A number with no matching source stays plain text rather than becoming a dead link.
- **Retry only what is transient:** rate limits, timeouts and 5xx errors retry with exponential backoff. Bad keys and validation errors fail immediately.
- **Layered caching:** search results (1 hour), page text (6 hours), embeddings keyed by content hash (24 hours), and query plans (6 hours). The embedding cache key includes model, dimension and task type, so changing any of them cannot return stale vectors.
- **Why SSE instead of WebSockets?** Traffic is one-way, SSE works over plain HTTP, and browsers reconnect automatically.
- **Why an in-memory vector store?** Each run is isolated and short-lived, so persistence adds little. It also avoids native dependencies that locked-down machines can block. The retriever is a thin layer, so moving to Qdrant, pgvector or Chroma only touches `vectorstore.py`.
- **Why call the embeddings API directly?** A small custom `Embeddings` class using `httpx` keeps dependencies light, uses separate document and query task types for better retrieval, and handles rate limits with backoff.
- **Bounded resources:** a per-run timeout, a concurrency cap, a per-IP rate limit, a daily cap, expiring run ids, and guaranteed cleanup when a run ends or the browser disconnects.

## Limitations

- The vector store and caches live in memory, so they reset on restart and the server must run a single worker. Scaling out would need Redis or a persistent vector database.
- Cancelling stops streaming and cleanup, but the step already running finishes in its thread.
- Some sites block scraping. The loader falls back to Tavily's snippet for those pages.
- Report quality depends on the LLM and on what web search returns. Check important claims against the cited sources.
- Verification only covers sentences that carry a citation.
- The per-IP limit relies on a proxy header, so the daily cap is the real backstop for API quotas.
- Free-tier API limits can slow runs, and a free Render service sleeps when idle.

## Roadmap

- [x] Claim verification step
- [x] Retries, caching, run limits and cancel button
- [x] Evaluation harness
- [x] Public deployment
- [ ] Tests and CI (pytest, GitHub Actions)
- [ ] Report history and export (Markdown, PDF)
- [ ] Hybrid retrieval (BM25 plus vector) and reranking
- [ ] Follow-up questions on a finished report
- [ ] Persistent vector store option (Qdrant or pgvector)
- [ ] Upload your own documents

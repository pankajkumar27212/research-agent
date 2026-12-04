# AI Research Assistant Agent

An AI research agent that takes a question, searches the web, grades the sources it finds, and writes a structured markdown report with numbered citations. Progress streams to the browser live, so you see each step of the agent as it happens.

> Add a screenshot or GIF here: `docs/demo.gif`
> ![Demo](docs/demo.gif)

## Features

- **Multi-step agent workflow** built with LangGraph: plan, search, grade, rewrite (if needed), synthesize
- **Self-correcting retrieval**: if too few relevant passages are found, the agent rewrites its queries and searches again (capped at 2 retries)
- **RAG pipeline**: page fetching and cleaning, chunking, embeddings, vector search
- **Source citations**: every chunk carries its URL and title from indexing through to the final report, so `[1]`, `[2]` in the text link to real sources
- **Live progress** over Server-Sent Events (SSE), rendered as a timeline in the UI
- **Swappable components**: the LLM and the embeddings sit behind small interfaces (`llm.py`, `embeddings.py`)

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
    end

    S --> T[Tavily search]
    S --> F[Fetch and clean pages]
    F --> C[Chunk]
    C --> E[Embed with Gemini]
    E --> V[(Vector store)]
    GR --> V
    P & GR & RW & SY --> L[Gemini LLM]
    SY --> UI
```

### How a run works

1. **Plan**: the LLM breaks the question into 2 to 4 focused search queries.
2. **Search**: queries run in parallel through Tavily. Pages are fetched, cleaned with `trafilatura`, chunked, embedded and stored in a per-run vector store.
3. **Grade**: the top chunks for each query are retrieved by similarity, then an LLM grader keeps only the passages that directly help answer the question.
4. **Route**: with 4 or more relevant passages the agent moves on. Otherwise it goes to **rewrite**, which produces new queries using different wording, and loops back to search. After 2 retries it synthesizes with what it has.
5. **Synthesize**: the LLM writes a report using only the numbered sources, citing each claim. Only sources actually cited are returned in the sources list.

## Tech stack

| Layer | Technology |
|---|---|
| Agent orchestration | LangGraph, LangChain |
| LLM | Google Gemini (via `langchain-google-genai`) |
| Embeddings | Gemini embeddings (`gemini-embedding-001`) over REST |
| Web search | Tavily API |
| Page extraction | httpx, trafilatura |
| Vector store | LangChain `InMemoryVectorStore` (one isolated store per run) |
| Backend | FastAPI, Server-Sent Events (`sse-starlette`) |
| Frontend | React, Vite, `react-markdown` |
| Observability | LangSmith (optional) |

## Project structure

```
research-agent/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app and CORS
│   │   ├── config.py          # settings loaded from .env
│   │   ├── schemas.py         # request/response models
│   │   ├── api/routes.py      # POST /research, GET /research/{id}/stream
│   │   ├── agent/
│   │   │   ├── state.py       # graph state schema
│   │   │   ├── graph.py       # graph wiring and retry loop
│   │   │   ├── nodes.py       # plan, search, grade, rewrite, synthesize
│   │   │   ├── prompts.py
│   │   │   └── llm.py         # LLM factory (swap providers here)
│   │   └── rag/
│   │       ├── loader.py      # search, fetch, clean
│   │       ├── chunker.py
│   │       ├── embeddings.py  # Gemini embeddings with backoff
│   │       ├── vectorstore.py
│   │       └── retriever.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── api.js             # fetch + EventSource client
│       └── components/        # Timeline.jsx, Report.jsx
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
git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git
cd YOUR_REPO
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
uvicorn app.main:app --reload --reload-dir app
```

Check it at http://localhost:8000/health. Interactive API docs are at http://localhost:8000/docs.

### 3. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and ask a question.

To point the UI at a different backend, set `VITE_API_URL` in `frontend/.env.local`.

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
event: done    data: {"report": "# ...", "citations": [{"id": 1, "title": "...", "url": "..."}]}
event: error   data: {"message": "..."}
```

The flow uses two endpoints because the browser `EventSource` API only supports GET requests, so the query cannot be sent in the stream request itself.

Quick test from a terminal:

```bash
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d '{"query": "What are the main differences between LangGraph and LangChain?"}'

curl -N http://localhost:8000/research/RUN_ID/stream
```

## Design decisions

- **Why grade and loop?** Vector similarity measures how close text is, not whether it answers the question. An LLM grader filters noise before synthesis, and the conditional retry loop lets the agent recover from weak search results instead of failing silently. The retry cap bounds cost and latency.
- **How do citations work?** Each chunk keeps `url` and `title` metadata through indexing, retrieval and grading. The synthesizer numbers the unique sources, the model cites them as `[n]`, and the frontend maps those numbers to links. A number with no matching source stays plain text rather than becoming a dead link.
- **Why SSE instead of WebSockets?** Traffic is one-way (server to client), SSE works over plain HTTP, and browsers reconnect automatically.
- **Why an in-memory vector store?** Each run is isolated and short-lived, so persistence adds little. It also avoids native dependencies that some locked-down Windows machines block. The retriever is a thin layer, so moving to Qdrant, pgvector or Chroma only touches `vectorstore.py`.
- **Why call the embeddings API directly?** A small custom `Embeddings` class using `httpx` keeps the dependency list light, uses separate document and query task types for better retrieval, and handles rate limits with backoff.
- **Rate limits:** page text is capped, chunks are larger, and only 2 pages are fetched per query, which keeps each run within free-tier embedding quotas.

## Limitations

- The vector store lives in memory, so runs are not persisted and the server holds state per active run.
- Pending run ids are stored in process memory, so a server restart invalidates them. A multi-worker deployment would need Redis or similar.
- Some sites block scraping. The loader falls back to Tavily's snippet for those pages.
- Report quality depends on the LLM and on what the web search returns. The report is an aid for research, so check important claims against the sources.
- Free-tier API limits can slow runs or cause rate-limit retries.

## Roadmap

- [ ] Cache search results and embeddings per query
- [ ] Persistent vector store option (Qdrant or pgvector)
- [ ] Report history
- [ ] Evaluation script (citation coverage and relevance on a fixed question set)
- [ ] Tests for routing, citation logic and chunking
- [ ] Docker and docker-compose setup

## License

MIT. See `LICENSE`. 

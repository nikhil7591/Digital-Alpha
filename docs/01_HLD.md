# 01 — High-Level Design (HLD)

> Author: AI Engineering • Status: Approved for build • Version: 1.0

## 1. Executive Summary

The Multi-Modal Travel Assistant is a single-page Streamlit application backed by a
LangGraph agent. Given a city name, the agent autonomously chooses a knowledge source,
retrieves a written summary, a 7-day weather forecast, and an image gallery, and renders
them as a rich UI (text + line chart + image grid). The system demonstrates **conditional
routing**, **parallel tool execution**, **structured output**, and **conversational
memory**.

## 2. Goals & Non-Goals

**Goals**
- Build a graph-driven agent (no `create_tool_calling_agent`-style black boxes).
- Show conditional routing between a local vector store and a live web-search fallback.
- Run independent tool calls (weather + images) in parallel.
- Emit a typed Pydantic object that the UI consumes — never raw markdown.
- Preserve session context across turns via a checkpointer.

**Non-Goals**
- Multi-user authentication or persistence across machines.
- Production-grade observability (basic logging only).
- Mobile-responsive design beyond what Streamlit gives for free.
- Real-time websocket streaming of partial tokens.

## 3. System Context Diagram

```
                 ┌──────────────────────────┐
                 │      End User (browser)  │
                 └──────────────┬───────────┘
                                │ HTTP (Streamlit session)
                                ▼
        ┌────────────────────────────────────────────┐
        │              Streamlit App                 │
        │  (app.py — UI, session state, error walls) │
        └──────────────┬─────────────────────────────┘
                       │ invoke(state, thread_id)
                       ▼
        ┌────────────────────────────────────────────┐
        │            LangGraph Orchestrator          │
        │  (router → retrieve → fan-out → output)    │
        └──┬───────────┬──────────┬─────────┬────────┘
           │           │          │         │
           ▼           ▼          ▼         ▼
     ┌──────────┐ ┌─────────┐ ┌────────┐ ┌─────────────┐
     │ ChromaDB │ │  Tavily │ │ OWM    │ │  Unsplash   │
     │ (local)  │ │  Search │ │ Weather│ │  Images     │
     └──────────┘ └─────────┘ └────────┘ └─────────────┘
                       │
                       ▼
              ┌──────────────────┐
              │  LLM (Groq /     │
              │  OpenAI / Claude)│
              └──────────────────┘
```

## 4. Logical Architecture (5 layers)

| Layer | Responsibility | Key Modules |
|-------|----------------|-------------|
| **Presentation** | Render UI, capture input, surface errors | `app.py` |
| **Orchestration** | Compile and invoke the LangGraph, manage state | `src/graph.py`, `src/state.py` |
| **Reasoning** | LLM calls, prompt templates, structured-output parsing | `src/llm.py`, `src/schemas.py` |
| **Tooling** | Wrap external/mock APIs with retries and timeouts | `src/tools/*.py` |
| **Persistence** | Vector store + checkpointer | `src/vectorstore/`, `src/memory.py` |

## 5. End-to-End Data Flow

1. User types `"Tell me about Kyoto"` and hits **Run**.
2. `app.py` builds an `AgentState` with `user_query` and a `thread_id` from session state.
3. `graph.invoke(state, config={"configurable": {"thread_id": ...}})` is called.
4. **Router node** extracts the city, runs a similarity search in ChromaDB. If the top
   score ≥ 0.75, route = `"vector"`; otherwise `"web"`.
5. **Retrieval node** (vector or web) populates `state.city_summary`.
6. **Fan-out** — `weather_node` and `images_node` run **concurrently** via LangGraph's
   parallel-edge support (also implemented with `asyncio.gather` inside each node).
7. **Output node** invokes the LLM with `with_structured_output(TravelResponse)` to fuse
   summary + weather + images into a typed Pydantic object.
8. State is checkpointed to memory under the current `thread_id`.
9. `app.py` reads `state.final_response` and renders three panels.

## 6. Component Catalog

### 6.1 Streamlit App (`app.py`)
- Single page with a text input, a "Run" button, and three render zones.
- Holds `thread_id` in `st.session_state` for memory continuity.
- Wraps the graph call in `try/except` and surfaces friendly errors per failed tool.

### 6.2 LangGraph Orchestrator (`src/graph.py`)
- Defines nodes, edges, and one conditional edge (`router → vector | web`).
- Compiles with a `MemorySaver` checkpointer.
- Exposes `build_graph() -> CompiledGraph`.

### 6.3 Router (`src/nodes/router.py`)
- Lightweight LLM call (or rule-based regex) to **extract city** from the query.
- Decides route by checking similarity score against threshold `0.75`.
- Detects **follow-up intent** ("next week", "tomorrow") and emits `route="weather_only"`
  to skip summary/images.

### 6.4 Retrieval Nodes
- **`vector_node`** — pulls top-3 chunks from ChromaDB, condenses with the LLM.
- **`web_node`** — calls `tavily_search`, condenses results with the LLM.

### 6.5 Parallel Fetch Nodes
- **`weather_node`** — async call to OpenWeatherMap or mock; returns 7 `ForecastDay`s.
- **`images_node`** — async call to Unsplash or mock; returns 6 image URLs.

### 6.6 Manual Tool Executor (`src/nodes/tool_executor.py`)
- For Distinction 1: parses raw `tool_calls` from the LLM response, dispatches to the
  Python function, wraps the result in a `ToolMessage`, appends to state, and loops.

### 6.7 Output Builder (`src/nodes/output_builder.py`)
- Calls `llm.with_structured_output(TravelResponse).invoke(...)` to produce the final
  Pydantic object that the UI consumes.

### 6.8 Vector Store (`src/vectorstore/`)
- ChromaDB persisted under `data/chroma/`.
- Seeded once on first run with Paris / Tokyo / New York facts (≥ 3 paragraphs each).

### 6.9 Memory (`src/memory.py`)
- `MemorySaver` in dev; swappable for `SqliteSaver` if persistence across restarts is
  desired.

## 7. Cross-Cutting Concerns

| Concern | Approach |
|---------|----------|
| **Logging** | `structlog` at INFO; each node logs `node`, `thread_id`, `duration_ms`. |
| **Errors** | Each tool wrapped in `try/except` returning a tagged error object; the output node degrades gracefully (e.g., empty `image_urls` rather than total failure). |
| **Timeouts** | 5s per HTTP tool call via `httpx.AsyncClient(timeout=5)`. |
| **Retries** | One retry with exponential backoff on 5xx / network errors. |
| **Secrets** | `.env` loaded via `python-dotenv`; never committed. |
| **Concurrency** | `asyncio` inside nodes + LangGraph parallel edges between nodes. |
| **Caching** | Optional `functools.lru_cache` on `get_weather(city, date)` for repeats. |

## 8. Tech-Stack Decisions & Rationale

| Choice | Why | Alternatives considered |
|--------|-----|--------------------------|
| **LangGraph** | Required. Graph-first model fits the routing + fan-out pattern. | LangChain Expression Language (less explicit), CrewAI (too opinionated) |
| **Streamlit** | Required. Fastest path to a multi-widget UI in Python. | Gradio (worse charts), FastAPI+React (overkill) |
| **Groq (Llama-3.1-70B)** | Free, sub-second TTFT, OpenAI-compatible. | OpenAI GPT-4o (paid), Claude 3.5 Sonnet (paid) |
| **ChromaDB** | Embedded, no server, persisted to disk. | FAISS (no metadata), LanceDB (newer) |
| **HuggingFace MiniLM** | Local embeddings, no API cost. | OpenAI `text-embedding-3-small` |
| **OpenWeatherMap** | Standard, 5-day/3-hour forecast on free tier. | Open-Meteo (no key, simpler) |
| **Unsplash** | High-quality photos, generous dev tier. | Pexels, hard-coded mocks |
| **Tavily** | Built for agents, single-call summarization. | DuckDuckGo (no key), SerpAPI |

## 9. Quality Attributes (Targets)

| Attribute | Target |
|-----------|--------|
| **Latency** | ≤ 6 s end-to-end on cache miss; ≤ 1 s on follow-up (`weather_only`). |
| **Availability (dev)** | Graceful degradation if any single tool fails. |
| **Cost** | $0 with mock APIs; ~$0.01/query with paid LLM. |
| **Throughput** | 1 concurrent user (Streamlit default) — out of scope to scale. |

## 10. Deployment View

Local dev only for the assignment. One process: `streamlit run app.py`. ChromaDB lives in
`./data/chroma`. Optional Docker image with `python:3.11-slim` and a `CMD streamlit run`
instruction is sketched in `05_PROJECT_STRUCTURE.md`.

## 11. Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| API rate limits during the demo | Mocks toggleable via `USE_MOCKS=true` env var. |
| LLM emits malformed JSON | Use `with_structured_output(Pydantic)` — framework retries. |
| Vector miss for misspelled city | Lower threshold to 0.7 + fuzzy-match fallback. |
| Parallel node race conditions on `state` | Each node returns a **partial state update**; LangGraph merges deterministically. |

## 12. Open Questions (resolved at LLD time)

- Should the router use the LLM or regex for city extraction? → **LLM** (cheaper than getting it wrong; documented in LLD §4).
- Persisted memory across server restarts? → **No** for v1, `MemorySaver` is fine.
- Streaming partial tokens to UI? → **No** for v1, render after full graph completes.

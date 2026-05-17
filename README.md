# NexTrip — AI Travel Intelligence System

NexTrip is a LangGraph-powered travel assistant that takes any city and returns a rich travel page — **written summary + 7-day weather chart + image gallery** — rendered in Streamlit.

## Architecture at a glance

```
User → Streamlit → LangGraph Graph
                        │
                    [router]
                   /    |    \
          [vector]  [web]  [weather_only]  ← follow-up shortcut
              │       │
         ┌────┴────┐
         │         │  ← parallel fan-out
     [weather]  [images]
         │         │
         └────┬────┘  ← fan-in
           [output]
              │
        TravelResponse (Pydantic)
              │
         Streamlit UI
```

Full design docs → [`docs/`](docs/README.md)  
Graph topology image → [`assets/graph.png`](assets/graph.png) (generated on first run)

## Tech stack (all free / no paid API required)

| Layer | Choice |
|-------|--------|
| LLM | **Groq** `llama-3.3-70b-versatile` — free, sub-second |
| Weather | **Open-Meteo** — no API key, completely free |
| Images | **Pexels** (optional key) or curated mock URLs |
| Web Search | **DuckDuckGo** — no API key |
| Embeddings | **HuggingFace `all-MiniLM-L6-v2`** — local, free |
| Vector DB | **ChromaDB** — embedded, no server |

## Distinction features

- ✅ **Manual tool-execution loop** (`src/nodes/tool_executor.py`) — hand-rolls the ReAct
  protocol without using LangChain's `ToolNode`
- ✅ **Parallel fan-out** — `weather` and `images` nodes execute concurrently
- ✅ **Conversational memory** — `MemorySaver` checkpointer; follow-up queries like
  *"what about next week?"* reuse cached summary and skip redundant fetches

## Quick start

```bash
# 1. Clone & create virtual env
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Open .env and paste your GROQ_API_KEY (the ONLY required key)

# 4. Seed the vector store (idempotent — safe to re-run)
python -m src.vectorstore.seed_data

# 5. (Optional) generate graph topology image
python scripts/render_graph.py

# 6. Run
streamlit run app.py
# → open http://localhost:8501
```

## Zero-key demo mode

```bash
USE_MOCKS=true streamlit run app.py
```

Works fully offline — no API keys required.

## Running tests

```bash
pytest
```

## Project layout

```
NexTrip/
├── app.py                  Streamlit entrypoint
├── requirements.txt
├── .env.example
├── src/
│   ├── state.py            AgentState TypedDict
│   ├── schemas.py          Pydantic models (ForecastDay, TravelResponse …)
│   ├── llm.py              LLM factory + prompt templates
│   ├── memory.py           MemorySaver factory
│   ├── graph.py            build_graph()
│   ├── nodes/              One file per LangGraph node
│   ├── tools/              HTTP wrappers (Open-Meteo, Pexels, DuckDuckGo)
│   ├── vectorstore/        ChromaDB client + seed data
│   └── utils/              Logging, retry helpers
├── tests/
├── scripts/
└── docs/                   Full HLD / LLD / API specs
```

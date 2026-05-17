# 02 — Low-Level Design (LLD)

> Companion to `01_HLD.md`. This document specifies **every node, schema, and contract**
> with enough detail that two engineers could implement it independently and produce
> compatible code.

## 1. Module Map

```
src/
├── state.py              # AgentState (TypedDict)
├── schemas.py            # Pydantic IO models
├── llm.py                # LLM client factory + prompt templates
├── memory.py             # Checkpointer factory
├── graph.py              # build_graph()
├── nodes/
│   ├── router.py
│   ├── vector_retrieve.py
│   ├── web_search.py
│   ├── weather.py
│   ├── images.py
│   ├── tool_executor.py  # manual tool loop (Distinction 1)
│   └── output_builder.py
├── tools/
│   ├── weather_tool.py   # real OpenWeatherMap + mock toggle
│   ├── image_tool.py     # real Unsplash + mock toggle
│   ├── search_tool.py    # Tavily + DuckDuckGo fallback
│   └── registry.py       # TOOLS = {"get_weather": ..., ...}
├── vectorstore/
│   ├── client.py
│   └── seed_data.py
└── utils/
    ├── logging.py
    └── retry.py
```

## 2. State Schema (`src/state.py`)

```python
from typing import TypedDict, Optional, Literal, Annotated
from operator import add
from langchain_core.messages import BaseMessage
from src.schemas import ForecastDay, TravelResponse

class AgentState(TypedDict, total=False):
    # ---- inputs ----
    user_query: str                            # raw user text
    thread_id: str                             # for checkpointer
    # ---- routing ----
    city: Optional[str]                        # extracted by router
    route: Literal["vector", "web", "weather_only"]
    is_followup: bool
    # ---- retrieval ----
    retrieved_chunks: list[str]                # from vector store
    web_results: list[dict]                    # raw tavily/ddg payload
    city_summary: Optional[str]
    # ---- parallel fetch ----
    weather_forecast: Optional[list[ForecastDay]]
    image_urls: Optional[list[str]]
    # ---- llm conversation (for manual tool loop) ----
    messages: Annotated[list[BaseMessage], add]
    # ---- final ----
    final_response: Optional[TravelResponse]
    errors: Annotated[list[dict], add]         # accumulating, non-fatal
```

The `Annotated[..., add]` reducer is what lets parallel nodes both append to `messages`
and `errors` without overwriting each other.

## 3. Pydantic Schemas (`src/schemas.py`)

```python
from pydantic import BaseModel, Field, HttpUrl
from datetime import date

class ForecastDay(BaseModel):
    date: date
    temp_min_c: float = Field(..., description="Min temp Celsius")
    temp_max_c: float
    condition: str = Field(..., description="e.g. 'Sunny', 'Light rain'")
    humidity_pct: int = Field(..., ge=0, le=100)
    wind_kph: float

class TravelImage(BaseModel):
    url: HttpUrl
    photographer: str | None = None
    alt_text: str | None = None

class TravelResponse(BaseModel):
    """The single object the UI consumes."""
    city: str
    city_summary: str = Field(..., min_length=120, max_length=1200)
    weather_forecast: list[ForecastDay] = Field(..., min_length=5, max_length=7)
    image_urls: list[HttpUrl] = Field(..., min_length=3, max_length=8)
    source: Literal["vector_store", "web_search"]
    generated_at: datetime
```

## 4. Node Contracts

Every node has the same shape:

```python
def some_node(state: AgentState) -> dict:
    """Returns a *partial* state update (just the keys it changes)."""
```

### 4.1 `router_node`

| | |
|---|---|
| **Inputs** | `state.user_query`, prior `state.city` |
| **Outputs** | `{"city": ..., "route": ..., "is_followup": ...}` |
| **Logic** | (1) LLM call with `with_structured_output(RouterDecision)` extracts the city + intent. (2) If `prior_city == new_city` and intent is `"weather_question"` → `route = "weather_only"`. (3) Else `vector_store.similarity_search_with_score(city, k=1)`; if score ≥ 0.75 → `vector`, else `web`. |
| **Failure** | If extraction fails, default `route = "web"` and let downstream salvage. |

```python
class RouterDecision(BaseModel):
    city: str
    intent: Literal["overview", "weather_question", "image_question"]
```

### 4.2 `vector_retrieve_node`

| | |
|---|---|
| **Inputs** | `state.city` |
| **Outputs** | `{"retrieved_chunks": [...], "city_summary": "..."}` |
| **Logic** | Top-3 chunks via cosine similarity → stuff into a "summarize this" prompt → LLM returns 150-200 word summary. |

### 4.3 `web_search_node`

| | |
|---|---|
| **Inputs** | `state.city` |
| **Outputs** | `{"web_results": [...], "city_summary": "..."}` |
| **Logic** | `tavily.search(f"Travel guide to {city} — culture, food, must-see")` → take `answer` field if present, else top-3 results → summarize. |
| **Fallback** | If Tavily fails, call `duckduckgo_search` (no key needed). |

### 4.4 `weather_node` (async)

```python
async def weather_node(state: AgentState) -> dict:
    try:
        days = await get_weather_async(state["city"], days=7)
        return {"weather_forecast": days}
    except Exception as e:
        return {"weather_forecast": [], "errors": [{"node": "weather", "msg": str(e)}]}
```

### 4.5 `images_node` (async)

```python
async def images_node(state: AgentState) -> dict:
    try:
        urls = await get_images_async(state["city"], count=6)
        return {"image_urls": urls}
    except Exception as e:
        return {"image_urls": [], "errors": [{"node": "images", "msg": str(e)}]}
```

### 4.6 `tool_executor_node` (Distinction 1 — manual tool loop)

```python
def tool_executor_node(state: AgentState) -> dict:
    last = state["messages"][-1]
    if not getattr(last, "tool_calls", None):
        return {}
    new_msgs = []
    for tc in last.tool_calls:                       # raw payload
        fn = TOOL_REGISTRY[tc["name"]]              # dispatch
        result = fn(**tc["args"])                    # execute
        new_msgs.append(
            ToolMessage(content=json.dumps(result, default=str),
                        tool_call_id=tc["id"])
        )
    return {"messages": new_msgs}
```

The graph re-routes back to the LLM node until `tool_calls` is empty (classic ReAct
loop), proving you know the underlying protocol.

### 4.7 `output_builder_node`

```python
def output_builder_node(state: AgentState) -> dict:
    structured_llm = get_llm().with_structured_output(TravelResponse)
    prompt = OUTPUT_BUILDER_PROMPT.format(
        city=state["city"],
        summary=state["city_summary"],
        weather=state["weather_forecast"],
        images=state["image_urls"],
        source="vector_store" if state["route"] == "vector" else "web_search",
    )
    response = structured_llm.invoke(prompt)
    return {"final_response": response}
```

## 5. Graph Wiring (`src/graph.py`)

```python
def build_graph() -> CompiledGraph:
    g = StateGraph(AgentState)

    g.add_node("router", router_node)
    g.add_node("vector_retrieve", vector_retrieve_node)
    g.add_node("web_search", web_search_node)
    g.add_node("weather", weather_node)
    g.add_node("images", images_node)
    g.add_node("output", output_builder_node)

    g.set_entry_point("router")

    g.add_conditional_edges(
        "router",
        lambda s: s["route"],
        {
            "vector":       "vector_retrieve",
            "web":          "web_search",
            "weather_only": "weather",     # follow-up shortcut
        },
    )

    # fan-out: both retrievers go to BOTH weather and images
    for src in ("vector_retrieve", "web_search"):
        g.add_edge(src, "weather")
        g.add_edge(src, "images")

    # fan-in: output runs after BOTH weather and images
    g.add_edge("weather", "output")
    g.add_edge("images", "output")
    g.add_edge("output", END)

    return g.compile(checkpointer=MemorySaver())
```

LangGraph's parallel-edge semantics: when two edges point at the same successor, that
successor waits for **all** predecessors and merges their partial state updates via the
declared reducers — that is the implementation of fan-in.

## 6. Parallel Execution (Distinction 2)

Two layers of parallelism:
1. **Graph level** — `weather` and `images` are independent siblings; LangGraph schedules
   them concurrently on the same step.
2. **Node level** — each async node uses `httpx.AsyncClient` and may further parallelize
   its own sub-requests with `asyncio.gather` (e.g., fetching weather + AQI together).

```python
# inside weather_node
async with httpx.AsyncClient(timeout=5) as client:
    today, forecast = await asyncio.gather(
        client.get(OWM_CURRENT_URL, params=...),
        client.get(OWM_FORECAST_URL, params=...),
    )
```

## 7. Memory / Checkpointer (Distinction 3)

```python
from langgraph.checkpoint.memory import MemorySaver
memory = MemorySaver()
graph = builder.compile(checkpointer=memory)

# in app.py
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
cfg = {"configurable": {"thread_id": st.session_state.thread_id}}
result = graph.invoke({"user_query": q}, config=cfg)
```

On follow-up turns the prior `state` (including `city_summary`, `image_urls`) is
restored automatically. The router detects the follow-up and emits
`route="weather_only"`, so only `weather_node → output_node` runs — re-using cached
summary and images straight from memory.

## 8. Vector Store Design

| | |
|---|---|
| **Engine** | ChromaDB persisted to `./data/chroma/` |
| **Collection** | `cities` |
| **Document granularity** | One chunk per ~400-token paragraph |
| **Embedding model** | `sentence-transformers/all-MiniLM-L6-v2` (384-dim) |
| **Metadata** | `{"city": "Paris", "section": "history" \| "food" \| "culture"}` |
| **Seed cities** | Paris, Tokyo, New York (≥ 3 paragraphs each, sourced from Wikipedia) |
| **Threshold** | Cosine similarity ≥ 0.75 to count as "known" |

`vectorstore/seed_data.py` is idempotent — re-runs no-op if collection already populated.

## 9. LLM Prompt Templates

```python
ROUTER_PROMPT = """Extract the city from the user query and classify intent.
Return JSON {city, intent}.

Query: {query}
Previous city in conversation: {prev_city}"""

SUMMARIZE_PROMPT = """You are a travel writer. Using ONLY the context below,
write a 150-200 word vivid summary of {city}. Cover history, food, must-see.

Context:
{context}"""

OUTPUT_BUILDER_PROMPT = """Produce a TravelResponse for {city}.
Use the summary, weather, and images provided verbatim. Do not invent data."""
```

## 10. Error Handling Strategy

| Failure | Behavior |
|---------|----------|
| Vector miss | Auto-fall through to `web_search` |
| Web search 5xx | Return `city_summary="(unavailable)"`, log error, continue |
| Weather API down | `weather_forecast=[]`, UI hides chart, shows banner |
| Images API down | `image_urls=[]`, UI hides gallery, shows banner |
| LLM structured-output validation error | One retry with stricter prompt; then surface error UI |
| Total LLM outage | Streamlit shows a single red box: "Reasoning service unavailable, try again" |

Non-fatal errors accumulate in `state.errors[]` and are displayed in an `st.expander
("Diagnostics")` panel.

## 11. Logging

```python
log.info("node.start", node="router", thread_id=tid)
log.info("node.end",   node="router", thread_id=tid, duration_ms=42, route="vector")
```

All structured JSON; pipe to `stdout` in dev, ship to file in prod.

## 12. Testing Strategy

| Layer | Test | Tool |
|-------|------|------|
| Tools | Mock HTTP responses, assert parsed schema | `pytest`, `respx` |
| Nodes | Pure-function tests: pass fake state in, assert partial state out | `pytest` |
| Graph | Snapshot tests for routing decisions on 6 canned queries | `pytest` |
| E2E | Spin up Streamlit headless, smoke-test a known + unknown city | `streamlit testing` API |
| Eval | LLM-as-judge: rate `city_summary` quality 1-5 on 20 cities | small offline script |

## 13. Sequence Diagram — first query (cache miss)

```
User    Streamlit    Graph    Router   Vector    Weather   Images    LLM
 │  query  │           │        │        │          │         │       │
 │────────▶│           │        │        │          │         │       │
 │         │ invoke    │        │        │          │         │       │
 │         │──────────▶│        │        │          │         │       │
 │         │           │route→  │        │          │         │       │
 │         │           │───────▶│        │          │         │       │
 │         │           │        │ vector │          │         │       │
 │         │           │        │───────▶│ summary  │         │       │
 │         │           │        │        │─────────▶│         │       │
 │         │           │        │        │          │ fan-out │       │
 │         │           │        │        │          │◀────────┤       │
 │         │           │        │        │          │ parallel│       │
 │         │           │        │        │          │  fetch  │       │
 │         │           │        │        │          │─────────│──────▶│
 │         │           │        │        │          │         │ build │
 │         │           │        │        │          │         │◀──────│
 │         │ Pydantic  │        │        │          │         │       │
 │         │◀──────────│        │        │          │         │       │
 │ render  │           │        │        │          │         │       │
 │◀────────│           │        │        │          │         │       │
```

## 14. Sequence Diagram — follow-up "next week?" (memory hit)

```
User    Streamlit    Graph    Checkpointer  Router   Weather   LLM
 │   q'    │            │           │          │        │       │
 │────────▶│            │           │          │        │       │
 │         │  invoke    │           │          │        │       │
 │         │───────────▶│  load tid │          │        │       │
 │         │            │──────────▶│          │        │       │
 │         │            │ prev state│          │        │       │
 │         │            │◀──────────│          │        │       │
 │         │            │ route='weather_only' │        │       │
 │         │            │───────────│─────────▶│        │       │
 │         │            │           │          │ fetch  │       │
 │         │            │           │          │───────▶│       │
 │         │            │           │          │        │ rebuild│
 │         │            │           │          │        │◀──────│
 │         │  response  │           │          │        │       │
 │◀────────│            │           │          │        │       │
```

## 15. Concurrency & Thread-Safety

LangGraph is **not** thread-safe at the `CompiledGraph` level for state mutation, but
each `invoke` carries its own `thread_id`, and Streamlit serializes calls per session.
Safe by construction.

## 16. Configuration (`.env` keys)

```dotenv
GROQ_API_KEY=...
OPENWEATHER_API_KEY=...
UNSPLASH_ACCESS_KEY=...
TAVILY_API_KEY=...
USE_MOCKS=false
LLM_PROVIDER=groq           # groq | openai | anthropic
LLM_MODEL=llama-3.1-70b-versatile
VECTOR_DIR=./data/chroma
LOG_LEVEL=INFO
```

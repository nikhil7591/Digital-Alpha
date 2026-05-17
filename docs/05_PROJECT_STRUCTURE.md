# 05 — Project Structure & Starter Code

> The complete file tree, what each file owns, and starter code snippets you can paste
> verbatim and start editing.

## 1. Directory layout

```
travel-assistant/
├── app.py                          # Streamlit entrypoint
├── requirements.txt
├── .env                            # local secrets (gitignored)
├── .env.example                    # template, committed
├── .gitignore
├── README.md                       # short architectural blurb (assignment req)
├── pyproject.toml                  # ruff / pytest config
│
├── assets/
│   └── graph.png                   # auto-generated topology image
│
├── data/
│   └── chroma/                     # ChromaDB persistence (gitignored)
│
├── docs/                           # the documentation you are reading
│   ├── README.md
│   ├── 01_HLD.md
│   ├── 02_LLD.md
│   ├── 03_API_SPECS.md
│   ├── 04_TOOLS_AND_APIS.md
│   ├── 05_PROJECT_STRUCTURE.md
│   └── 06_BUILD_PLAN.md
│
├── src/
│   ├── __init__.py
│   ├── state.py
│   ├── schemas.py
│   ├── llm.py
│   ├── memory.py
│   ├── graph.py
│   │
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── router.py
│   │   ├── vector_retrieve.py
│   │   ├── web_search.py
│   │   ├── weather.py
│   │   ├── images.py
│   │   ├── tool_executor.py
│   │   └── output_builder.py
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── weather_tool.py
│   │   ├── image_tool.py
│   │   ├── search_tool.py
│   │   ├── mock_tools.py
│   │   └── registry.py
│   │
│   ├── vectorstore/
│   │   ├── __init__.py
│   │   ├── client.py
│   │   └── seed_data.py
│   │
│   └── utils/
│       ├── __init__.py
│       ├── logging.py
│       └── retry.py
│
├── tests/
│   ├── test_router.py
│   ├── test_tools.py
│   ├── test_graph_routing.py
│   └── conftest.py
│
└── scripts/
    ├── render_graph.py             # writes assets/graph.png
    └── eval_summaries.py           # offline quality check
```

## 2. Responsibility table

| File | Owns | Should NOT do |
|------|------|---------------|
| `app.py` | UI, session state, error walls, invoking graph | Business logic, API calls |
| `src/state.py` | `AgentState` TypedDict + reducers | Logic |
| `src/schemas.py` | All Pydantic models for IO | LLM calls |
| `src/llm.py` | Provider abstraction (`get_llm()`), prompt templates | State manipulation |
| `src/memory.py` | Checkpointer factory | Anything else |
| `src/graph.py` | `build_graph()`, edges, conditional routing | Node implementation |
| `src/nodes/*.py` | One node per file, pure functions of state | HTTP calls (delegate to tools) |
| `src/tools/*.py` | HTTP, retries, schema mapping, mock toggle | Knowing about state/graph |
| `src/vectorstore/*.py` | Chroma client + seeding | LLM calls |
| `src/utils/*.py` | Logging, retry decorators, small helpers | Anything domain-specific |

## 3. Starter snippets

### 3.1 `app.py`
```python
import uuid
import streamlit as st
import pandas as pd
from src.graph import build_graph

st.set_page_config(page_title="Travel Assistant", layout="wide")
st.title("🧭 Multi-Modal Travel Assistant")

if "graph" not in st.session_state:
    st.session_state.graph = build_graph()
    st.session_state.thread_id = str(uuid.uuid4())

query = st.text_input("Ask about any city", placeholder="e.g. Tell me about Kyoto")
if st.button("Run", type="primary") and query:
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}
    with st.spinner("Thinking..."):
        try:
            result = st.session_state.graph.invoke({"user_query": query}, config=cfg)
        except Exception as e:
            st.error(f"Something broke: {e}")
            st.stop()

    resp = result["final_response"]

    # ---- summary ----
    st.subheader(resp.city)
    st.caption(f"Source: {resp.source.replace('_', ' ').title()}")
    st.markdown(resp.city_summary)

    # ---- chart ----
    if resp.weather_forecast:
        df = pd.DataFrame([d.model_dump() for d in resp.weather_forecast])
        st.line_chart(df.set_index("date")[["temp_min_c", "temp_max_c"]])
    else:
        st.warning("Weather data unavailable.")

    # ---- gallery ----
    if resp.image_urls:
        cols = st.columns(3)
        for col, url in zip(cols * 2, resp.image_urls[:6]):
            col.image(str(url), use_column_width=True)

    # ---- diagnostics ----
    if result.get("errors"):
        with st.expander("Diagnostics"):
            st.json(result["errors"])
```

### 3.2 `src/state.py`
```python
from typing import TypedDict, Optional, Literal, Annotated
from operator import add
from langchain_core.messages import BaseMessage
from src.schemas import ForecastDay, TravelResponse

class AgentState(TypedDict, total=False):
    user_query: str
    thread_id: str
    city: Optional[str]
    route: Literal["vector", "web", "weather_only"]
    is_followup: bool
    retrieved_chunks: list[str]
    web_results: list[dict]
    city_summary: Optional[str]
    weather_forecast: Optional[list[ForecastDay]]
    image_urls: Optional[list[str]]
    messages: Annotated[list[BaseMessage], add]
    final_response: Optional[TravelResponse]
    errors: Annotated[list[dict], add]
```

### 3.3 `src/schemas.py`
```python
from datetime import date, datetime
from pydantic import BaseModel, Field, HttpUrl
from typing import Literal

class ForecastDay(BaseModel):
    date: date
    temp_min_c: float
    temp_max_c: float
    condition: str
    humidity_pct: int = Field(ge=0, le=100)
    wind_kph: float

class TravelResponse(BaseModel):
    city: str
    city_summary: str = Field(min_length=120, max_length=1200)
    weather_forecast: list[ForecastDay] = Field(min_length=5, max_length=7)
    image_urls: list[HttpUrl] = Field(min_length=3, max_length=8)
    source: Literal["vector_store", "web_search"]
    generated_at: datetime
```

### 3.4 `src/llm.py`
```python
import os
from functools import lru_cache

@lru_cache
def get_llm():
    provider = os.getenv("LLM_PROVIDER", "groq")
    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=os.getenv("LLM_MODEL", "llama-3.1-70b-versatile"),
                        temperature=0.2)
    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=os.getenv("LLM_MODEL", "gpt-4o"), temperature=0.2)
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=os.getenv("LLM_MODEL", "claude-3-5-sonnet-latest"),
                             temperature=0.2)
    raise ValueError(f"Unknown provider {provider}")

ROUTER_PROMPT  = "..."         # see 02_LLD §9
SUMMARIZE_PROMPT = "..."
OUTPUT_BUILDER_PROMPT = "..."
```

### 3.5 `src/memory.py`
```python
from langgraph.checkpoint.memory import MemorySaver
_checkpointer = MemorySaver()
def get_checkpointer(): return _checkpointer
```

### 3.6 `src/graph.py`
```python
from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.memory import get_checkpointer
from src.nodes.router import router_node
from src.nodes.vector_retrieve import vector_retrieve_node
from src.nodes.web_search import web_search_node
from src.nodes.weather import weather_node
from src.nodes.images import images_node
from src.nodes.output_builder import output_builder_node

def build_graph():
    g = StateGraph(AgentState)
    g.add_node("router", router_node)
    g.add_node("vector_retrieve", vector_retrieve_node)
    g.add_node("web_search", web_search_node)
    g.add_node("weather", weather_node)
    g.add_node("images", images_node)
    g.add_node("output", output_builder_node)

    g.set_entry_point("router")
    g.add_conditional_edges(
        "router", lambda s: s["route"],
        {"vector": "vector_retrieve",
         "web":    "web_search",
         "weather_only": "weather"},
    )
    for src in ("vector_retrieve", "web_search"):
        g.add_edge(src, "weather")
        g.add_edge(src, "images")
    g.add_edge("weather", "output")
    g.add_edge("images",  "output")
    g.add_edge("output", END)

    return g.compile(checkpointer=get_checkpointer())
```

### 3.7 `src/tools/weather_tool.py`
```python
import os, asyncio, random, httpx
from datetime import date, timedelta
from src.schemas import ForecastDay

USE_MOCKS = os.getenv("USE_MOCKS", "false").lower() == "true"
OWM_URL = "https://api.openweathermap.org/data/2.5/forecast"

async def get_weather(city: str, days: int = 7) -> list[ForecastDay]:
    if USE_MOCKS:
        await asyncio.sleep(random.uniform(0.3, 0.7))
        return [
            ForecastDay(
                date=date.today() + timedelta(days=i),
                temp_min_c=12 + (i % 3) * 2,
                temp_max_c=22 + (i % 4) * 2,
                condition=random.choice(["Sunny", "Cloudy", "Light rain", "Clear"]),
                humidity_pct=55 + i,
                wind_kph=8 + i,
            )
            for i in range(days)
        ]
    async with httpx.AsyncClient(timeout=5) as c:
        r = await c.get(OWM_URL, params={
            "q": city, "units": "metric",
            "appid": os.environ["OPENWEATHER_API_KEY"],
            "cnt": days * 8,
        })
        r.raise_for_status()
        return _aggregate_to_daily(r.json(), days)
```

### 3.8 `src/nodes/router.py`
```python
from src.state import AgentState
from src.llm import get_llm, ROUTER_PROMPT
from src.vectorstore.client import vector_retrieve
from pydantic import BaseModel
from typing import Literal

class RouterDecision(BaseModel):
    city: str
    intent: Literal["overview", "weather_question", "image_question"]

def router_node(state: AgentState) -> dict:
    llm = get_llm().with_structured_output(RouterDecision)
    decision = llm.invoke(ROUTER_PROMPT.format(
        query=state["user_query"],
        prev_city=state.get("city") or "none",
    ))
    prev_city = state.get("city")
    if prev_city == decision.city and decision.intent == "weather_question":
        return {"city": decision.city, "route": "weather_only", "is_followup": True}

    top_score = vector_retrieve(decision.city, k=1).top_score
    route = "vector" if top_score >= 0.75 else "web"
    return {"city": decision.city, "route": route, "is_followup": False}
```

### 3.9 `src/nodes/tool_executor.py` (Distinction 1)
```python
import json
from langchain_core.messages import ToolMessage
from src.tools.registry import TOOL_REGISTRY
from src.state import AgentState

def tool_executor_node(state: AgentState) -> dict:
    last = state["messages"][-1]
    if not getattr(last, "tool_calls", None):
        return {}
    new = []
    for tc in last.tool_calls:
        fn = TOOL_REGISTRY[tc["name"]]
        try:
            result = fn(**tc["args"])
        except Exception as e:
            result = {"error": str(e)}
        new.append(ToolMessage(content=json.dumps(result, default=str),
                               tool_call_id=tc["id"]))
    return {"messages": new}
```

### 3.10 `scripts/render_graph.py`
```python
from src.graph import build_graph
png = build_graph().get_graph().draw_mermaid_png()
open("assets/graph.png", "wb").write(png)
print("wrote assets/graph.png")
```

### 3.11 `.gitignore`
```
.venv/
.env
data/chroma/
__pycache__/
*.pyc
.pytest_cache/
.ruff_cache/
```

### 3.12 Top-level `README.md` (short — the assignment asks for it)
```markdown
# Multi-Modal Travel Assistant

A LangGraph agent that takes a city and returns a summary + 7-day weather + image
gallery, rendered in Streamlit.

## Run
1. `pip install -r requirements.txt`
2. `cp .env.example .env` and fill in `GROQ_API_KEY`
3. `python -m src.vectorstore.seed_data`
4. `streamlit run app.py`

## Architecture
See [docs/01_HLD.md](docs/01_HLD.md) and [docs/02_LLD.md](docs/02_LLD.md).
Topology: `assets/graph.png`.

## Distinction features
- ✅ Manual tool-execution loop (`src/nodes/tool_executor.py`)
- ✅ Parallel fan-out of weather + images
- ✅ MemorySaver checkpointer with follow-up routing
```

## 4. Dockerfile (optional)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m src.vectorstore.seed_data
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]
```

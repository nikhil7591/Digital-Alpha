# 03 — API Specifications

> Every external/internal contract the system depends on. Use this as the single source
> of truth when implementing `src/tools/`.

## Conventions

- All times **UTC** unless stated.
- All temperatures **Celsius**.
- All wind speeds **kph**.
- Every tool returns either a typed dict matching its `Response` schema **or** raises a
  `ToolError(msg, code, retriable: bool)`.
- Latency budgets assume free-tier endpoints.

---

## 1. Internal Tool — `get_weather`

Wraps OpenWeatherMap (or mock). Used by `weather_node` and exposed as an LLM tool for
Distinction 1.

**Signature**
```python
async def get_weather(city: str, days: int = 7) -> list[ForecastDay]
```

**Request (to OWM)**
```
GET https://api.openweathermap.org/data/2.5/forecast
    ?q={city}&units=metric&appid={OPENWEATHER_API_KEY}&cnt={days*8}
```

**Internal Response Schema**
```json
[
  {
    "date": "2026-05-17",
    "temp_min_c": 14.2,
    "temp_max_c": 22.1,
    "condition": "Partly cloudy",
    "humidity_pct": 58,
    "wind_kph": 11.4
  }
]
```

**Errors**
| HTTP | Mapped to | Retriable |
|------|-----------|-----------|
| 401  | `ToolError("invalid key", "AUTH", False)` | no |
| 404  | `ToolError("city not found", "NOT_FOUND", False)` | no |
| 429  | `ToolError("rate limited", "RATE", True)` | yes |
| 5xx  | `ToolError("upstream", "UPSTREAM", True)` | yes |

**Latency budget:** ≤ 1.5 s p95. **Free-tier limits:** 60 calls/min, 1M/month.

**Mock contract** (`USE_MOCKS=true`):
- Sleeps `random.uniform(0.3, 0.7)` s to simulate latency.
- Returns deterministic 7-day list keyed by `hash(city)` so repeated calls are stable.

---

## 2. Internal Tool — `get_images`

Wraps Unsplash. Used by `images_node`.

**Signature**
```python
async def get_images(city: str, count: int = 6) -> list[TravelImage]
```

**Request (to Unsplash)**
```
GET https://api.unsplash.com/search/photos
    ?query={city}+travel&per_page={count}&orientation=landscape
Headers: Authorization: Client-ID {UNSPLASH_ACCESS_KEY}
```

**Internal Response Schema**
```json
[
  {
    "url": "https://images.unsplash.com/photo-...",
    "photographer": "Jane Doe",
    "alt_text": "Cherry blossoms in Kyoto"
  }
]
```

**Errors:** same family as weather. **Latency budget:** ≤ 2 s p95.

**Free-tier limit:** 50 requests/hour (dev). For demo, mock is safer.

---

## 3. Internal Tool — `web_search`

Wraps Tavily, with DuckDuckGo as a no-key fallback.

**Signature**
```python
def web_search(query: str, max_results: int = 5) -> WebSearchResult
```

**Request (Tavily)**
```
POST https://api.tavily.com/search
Body: {
  "api_key": "...",
  "query": "Travel guide to Snohomish — culture, food, must-see",
  "search_depth": "basic",
  "include_answer": true,
  "max_results": 5
}
```

**Internal Response Schema**
```json
{
  "answer": "Snohomish is a small historic town...",
  "results": [
    {"title": "...", "url": "...", "content": "..."},
    ...
  ]
}
```

**Latency budget:** ≤ 3 s p95.

**Fallback:** if Tavily 5xx/4xx → call `duckduckgo_search.ddg(query, max_results=5)`
and synthesize `answer` via the LLM.

---

## 4. Internal Tool — `vector_retrieve`

Local, never raises.

**Signature**
```python
def vector_retrieve(city: str, k: int = 3) -> VectorResult
```

**Response Schema**
```json
{
  "top_score": 0.83,
  "chunks": [
    {"text": "Paris is the capital of France...", "metadata": {"city": "Paris", "section": "overview"}},
    ...
  ]
}
```

**Behavior:** Returns `top_score=0.0` and `chunks=[]` if collection is empty. Routing
threshold (`0.75`) lives in the router node, not the tool.

---

## 5. LLM Provider Contract

The codebase abstracts the provider behind `src/llm.py::get_llm()`.

### 5.1 Groq (recommended, free)
```python
from langchain_groq import ChatGroq
llm = ChatGroq(model="llama-3.1-70b-versatile", temperature=0.2)
```
Endpoint: `https://api.groq.com/openai/v1/chat/completions` (OpenAI-compatible).

### 5.2 OpenAI
```python
from langchain_openai import ChatOpenAI
llm = ChatOpenAI(model="gpt-4o", temperature=0.2)
```

### 5.3 Anthropic
```python
from langchain_anthropic import ChatAnthropic
llm = ChatAnthropic(model="claude-3-5-sonnet-latest", temperature=0.2)
```

### 5.4 Tool-calling payload (Distinction 1)

When the agent asks the LLM to call a tool, the response will contain `tool_calls`:

```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_8h2",
      "name": "get_weather",
      "args": {"city": "Kyoto", "days": 7}
    }
  ]
}
```

Your `tool_executor_node` parses this raw payload (do not use `ToolNode`) and appends:

```json
{
  "role": "tool",
  "tool_call_id": "call_8h2",
  "content": "[{\"date\": \"...\", \"temp_min_c\": ...}, ...]"
}
```

### 5.5 Structured output contract

```python
class TravelResponse(BaseModel): ...
structured = llm.with_structured_output(TravelResponse)
result: TravelResponse = structured.invoke(prompt)
```

LangChain handles the JSON-mode/function-call plumbing per provider. On validation
failure it retries once; on second failure it raises `OutputParserException` which the
output node catches and falls back to a minimal `TravelResponse` populated from raw
state.

---

## 6. Final UI Contract — `TravelResponse`

This is what Streamlit consumes. **Stable API across versions** — bump a `schema_version`
field if you change it.

```json
{
  "city": "Kyoto",
  "city_summary": "Kyoto is Japan's former imperial capital ...",
  "weather_forecast": [
    {"date": "2026-05-17", "temp_min_c": 14.2, "temp_max_c": 22.1,
     "condition": "Partly cloudy", "humidity_pct": 58, "wind_kph": 11.4},
    ...
  ],
  "image_urls": [
    "https://images.unsplash.com/photo-...",
    ...
  ],
  "source": "web_search",
  "generated_at": "2026-05-17T10:32:11Z"
}
```

**Field-level UI mapping**
| Field | Widget |
|-------|--------|
| `city_summary` | `st.markdown` inside a card |
| `weather_forecast` | `st.line_chart(df.set_index("date")[["temp_min_c","temp_max_c"]])` |
| `image_urls` | `st.columns(3)` grid of `st.image` |
| `source` | small caption: "Source: Vector store / Web" |
| `generated_at` | footer timestamp |

---

## 7. Graph Invocation Contract

**Input**
```python
graph.invoke(
    {"user_query": "Tell me about Kyoto"},
    config={"configurable": {"thread_id": "user-abc"}},
)
```

**Output** — final `AgentState` dict; the UI reads `state["final_response"]` only.

**Streaming (optional)** — `graph.stream(...)` yields per-node updates if you want to
show progress badges in Streamlit.

---

## 8. Tool Registry (`src/tools/registry.py`)

The single map the manual executor dispatches on:

```python
TOOL_REGISTRY: dict[str, Callable] = {
    "get_weather":     get_weather_sync_wrapper,
    "get_images":      get_images_sync_wrapper,
    "web_search":      web_search,
    "vector_retrieve": vector_retrieve,
}

TOOL_SPECS = [               # given to the LLM via .bind_tools(...)
    {
        "name": "get_weather",
        "description": "7-day weather forecast for a city.",
        "parameters": {
            "type": "object",
            "properties": {
                "city":  {"type": "string"},
                "days":  {"type": "integer", "minimum": 1, "maximum": 7}
            },
            "required": ["city"]
        }
    },
    ...
]
```

---

## 9. Error Envelope (cross-cutting)

Every failure that does **not** kill the request is captured as:
```json
{"node": "weather", "code": "RATE", "msg": "rate limited", "retriable": true}
```
and pushed onto `state["errors"]`. The UI shows a `🟠 Partial result` chip if this
list is non-empty.

---

## 10. Rate-limit & cost summary

| Tool | Free quota | After quota |
|------|------------|-------------|
| Groq LLM | Generous free tier, ~30 req/min | n/a (still free) |
| OpenAI GPT-4o | $5 trial credit | ~$0.005/query |
| OpenWeatherMap | 60/min, 1M/month | $0.0014/call |
| Unsplash | 50/hr (dev), 5000/hr (prod) | free for dev |
| Tavily | 1000/month | $0.005/call |

Mock mode (`USE_MOCKS=true`) bypasses all of the above and is the recommended setting
for grading the assignment.

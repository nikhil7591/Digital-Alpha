# 06 — Build Plan

> A 4-day plan to take this from zero to submission. Each milestone has a clear "done"
> check so you always know if you can move on.

## Day 1 — Foundations (4 hrs)

| Task | Done when |
|------|-----------|
| Create repo, virtualenv, install `requirements.txt` | `python -c "import langgraph"` works |
| Write `src/schemas.py` and `src/state.py` | `pytest tests/test_schemas.py` passes |
| Write `src/llm.py` with provider switch | `get_llm().invoke("hi")` returns a string |
| Seed ChromaDB with Paris / Tokyo / NYC (3 paragraphs each) | `vector_retrieve("Paris").top_score > 0.8` |
| Write mock weather + mock image tools | Both return valid `ForecastDay` / URL lists |

## Day 2 — Graph backbone (4 hrs)

| Task | Done when |
|------|-----------|
| Implement `router_node` (LLM + threshold check) | Routes Paris→vector, Snohomish→web in unit test |
| Implement `vector_retrieve_node` + `web_search_node` | Both produce a non-empty `city_summary` |
| Implement `weather_node` + `images_node` (async) | Both return populated lists |
| Implement `output_builder_node` with structured output | Returns valid `TravelResponse` |
| Wire `build_graph()` with conditional edge + fan-out | `graph.invoke({"user_query": "Paris"})` returns a `TravelResponse` |
| Generate `assets/graph.png` | File exists, looks correct |

## Day 3 — Streamlit UI + distinctions (4 hrs)

| Task | Done when |
|------|-----------|
| Build `app.py` (input, button, summary, chart, gallery) | Localhost demo works for Paris |
| Add error walls + diagnostics expander | Killing weather mid-call still renders summary + images |
| Add `MemorySaver` + `thread_id` per Streamlit session | Two follow-up turns share state |
| Implement `weather_only` follow-up shortcut in router | Asking "next week?" skips vector/web/images |
| Implement manual `tool_executor_node` (Distinction 1) | LLM tool call → ToolMessage roundtrip works in isolated test |
| Confirm parallel execution actually parallel (Distinction 2) | Log timestamps show weather & images overlap |

## Day 4 — Polish & submit (3 hrs)

| Task | Done when |
|------|-----------|
| Top-level `README.md` with run instructions | A stranger can follow them |
| Render final `graph.png` | Saved in `assets/` |
| Run through 6 demo queries (3 known, 3 unknown, 1 follow-up) | All produce sensible output |
| Add a `USE_MOCKS=true` demo path | App works with no API keys |
| Lint with `ruff check src/` | No errors |
| Push to private GitHub repo, add reviewer | Reviewer can clone + run in <5 min |

## Acceptance criteria (matches the rubric)

| Rubric item | How we cover it |
|-------------|-----------------|
| Graph logic sound, edges defined correctly | `src/graph.py` is small, declarative, and reviewable |
| State is typed, code modular | `AgentState` TypedDict, one-responsibility files |
| Streamlit handles errors gracefully | Per-tool try/except + diagnostics expander |
| Attempted distinction challenges | All three: manual tool loop, parallel fan-out, memory + follow-up routing |

## Demo script for grading day

1. "Tell me about **Paris**." → vector path, full render.
2. "What about **next week**?" → weather_only path, sub-second response.
3. "Tell me about **Snohomish**." → web search path, full render.
4. Kill internet, re-ask Snohomish → graceful error in the diagnostics panel,
   not a stack trace.
5. Show `assets/graph.png` and walk through the 6 nodes.
6. Open `src/nodes/tool_executor.py` and explain the manual tool loop.

## Things to skip if you run out of time (priority order)

1. ❌ Docker — nice but not graded.
2. ❌ Real OpenWeatherMap key — mocks are fine.
3. ❌ Real Unsplash key — mocks are fine.
4. ❌ Eval script — only useful if you have time for polish.
5. ✅ Always keep: manual tool loop, parallel fan-out, memory + follow-up. These three
   are the rubric multiplier.

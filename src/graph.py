"""
src/graph.py
─────────────
LangGraph orchestrator — builds and compiles the travel assistant graph.

Graph topology:

    [START]
       │
    [router]  ──── conditional edge ────►  [vector_retrieve]
       │                                         │
       │                              ┌──────────┘
       │                              │    ┌─── [weather] ───┐
       │                              └───►│                  ├──► [output] ──► [END]
       │                                   └─── [images]  ───┘
       │
       ├──── "web"           ──────────►  [web_search]
       │                                      │      (same fan-out as above)
       │
       └──── "weather_only"  ──────────►  [weather]  ──►  [output]  ──►  [END]
                                          (images node skipped; uses cached image_urls)

Distinction features wired here:
  • Conditional routing  (router → vector | web | weather_only)
  • Parallel fan-out     (weather + images run concurrently)
  • MemorySaver          (compiled with checkpointer=get_checkpointer())
"""
from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, StateGraph

from src.memory import get_checkpointer
from src.nodes.images import images_node
from src.nodes.output_builder import output_builder_node
from src.nodes.router import router_node
from src.nodes.vector_retrieve import vector_retrieve_node
from src.nodes.weather import weather_node
from src.nodes.web_search import web_search_node
from src.state import AgentState
from src.utils.logging import get_logger

log = get_logger(__name__)


@lru_cache(maxsize=1)
def build_graph():
    """
    Build and compile the LangGraph state graph.

    Cached so the expensive graph compilation (and ChromaDB warm-up) happens
    only once per process lifetime, not on every Streamlit button click.
    """
    g = StateGraph(AgentState)

    # ── Register nodes ────────────────────────────────────────────────────────
    g.add_node("router",          router_node)
    g.add_node("vector_retrieve", vector_retrieve_node)
    g.add_node("web_search",      web_search_node)
    g.add_node("weather",         weather_node)
    g.add_node("images",          images_node)
    g.add_node("output",          output_builder_node)

    # ── Entry point ───────────────────────────────────────────────────────────
    g.set_entry_point("router")

    # ── Conditional edge: router → one of three paths ─────────────────────────
    g.add_conditional_edges(
        "router",
        _route_selector,
        {
            "vector":       "vector_retrieve",
            "web":          "web_search",
            "weather_only": "weather",     # follow-up shortcut (no summary/images fetch)
        },
    )

    # ── Fan-out: both retrieval nodes → weather AND images (parallel) ─────────
    for src in ("vector_retrieve", "web_search"):
        g.add_edge(src, "weather")
        g.add_edge(src, "images")

    # ── Fan-in: output waits for BOTH weather AND images ─────────────────────
    # (In the weather_only path, images never runs, so output only waits for weather)
    g.add_edge("weather", "output")
    g.add_edge("images",  "output")

    # ── Terminal edge ─────────────────────────────────────────────────────────
    g.add_edge("output", END)

    # ── Compile with memory checkpointer ─────────────────────────────────────
    compiled = g.compile(checkpointer=get_checkpointer())

    log.info("graph.compiled", nodes=list(g.nodes))
    return compiled


def _route_selector(state: dict) -> str:
    """Conditional edge function: read state["route"] and return the next node name."""
    route = state.get("route", "web")
    valid = {"vector", "web", "weather_only"}
    if route not in valid:
        log.warning("graph.invalid_route", route=route, fallback="web")
        return "web"
    return route

"""
src/nodes/vector_retrieve.py
─────────────────────────────
Vector retrieval node — used when the router decides the city is in ChromaDB.

Pulls the top-3 most relevant chunks and asks the LLM to synthesise them into
a vivid 150–250 word travel summary.
"""
from __future__ import annotations

import time

from src.llm import SUMMARIZE_FROM_CHUNKS_PROMPT, get_llm
from src.utils.logging import get_logger
from src.vectorstore.client import vector_retrieve

log = get_logger(__name__)


def vector_retrieve_node(state: dict) -> dict:
    """
    Retrieve chunks from ChromaDB and summarise with the LLM.

    Returns: {retrieved_chunks, city_summary}
    """
    t0        = time.monotonic()
    city      = state.get("city", "")
    thread_id = state.get("thread_id", "?")

    log.info("vector_retrieve.start", thread_id=thread_id, city=city)

    # ── Retrieve chunks ───────────────────────────────────────────────────────
    result = vector_retrieve(city, k=3)
    chunks = [c.text for c in result.chunks]

    if not chunks:
        log.warning("vector_retrieve.no_chunks", city=city)
        # Degrade gracefully — return an empty summary so downstream continues
        return {
            "retrieved_chunks": [],
            "city_summary": f"(No vector store data found for {city}.)",
        }

    # ── LLM summarisation ─────────────────────────────────────────────────────
    context = "\n\n---\n\n".join(chunks)
    prompt  = SUMMARIZE_FROM_CHUNKS_PROMPT.format(city=city, context=context)

    try:
        llm      = get_llm()
        response = llm.invoke(prompt)
        summary  = response.content.strip()
    except Exception as exc:
        log.error("vector_retrieve.llm_error", city=city, error=str(exc))
        summary = context[:800]  # fall back to raw text

    log.info(
        "vector_retrieve.end",
        thread_id=thread_id,
        city=city,
        chunks=len(chunks),
        summary_len=len(summary),
        duration_ms=int((time.monotonic() - t0) * 1000),
    )

    return {"retrieved_chunks": chunks, "city_summary": summary}

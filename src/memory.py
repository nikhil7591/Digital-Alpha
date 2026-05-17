"""
src/memory.py
─────────────
Checkpointer factory.

In development we use MemorySaver (in-process, reset on restart).
For production-across-restarts, swap the `_build_checkpointer` body to use
SqliteSaver or RedisSaver — the rest of the code is unaffected.
"""
from __future__ import annotations

import os

from langgraph.checkpoint.memory import MemorySaver

# Module-level singleton — one checkpointer per process lifetime.
# Streamlit re-runs on every widget interaction but this module is only
# imported once per process, so the memory persists across button clicks.
_checkpointer: MemorySaver | None = None


def get_checkpointer() -> MemorySaver:
    """Return (or lazily create) the global checkpointer."""
    global _checkpointer
    if _checkpointer is None:
        _checkpointer = _build_checkpointer()
    return _checkpointer


def _build_checkpointer() -> MemorySaver:
    backend = os.getenv("CHECKPOINT_BACKEND", "memory").lower()

    if backend == "memory":
        return MemorySaver()

    # ── Uncomment to enable SQLite persistence across server restarts ─────────
    # if backend == "sqlite":
    #     from langgraph.checkpoint.sqlite import SqliteSaver
    #     db_path = os.getenv("SQLITE_PATH", "./data/checkpoints.db")
    #     return SqliteSaver.from_conn_string(db_path)

    # ── Uncomment to enable Redis persistence ─────────────────────────────────
    # if backend == "redis":
    #     from langgraph.checkpoint.redis import RedisSaver
    #     return RedisSaver.from_conn_string(os.environ["REDIS_URL"])

    raise ValueError(f"Unknown CHECKPOINT_BACKEND '{backend}'")

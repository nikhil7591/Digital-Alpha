"""
src/nodes/tool_executor.py
───────────────────────────
Manual tool-execution loop — Distinction Feature 1.

This node implements the ReAct inner loop by hand, without using LangChain's
built-in ToolNode. It:

  1. Inspects the last message in state["messages"].
  2. If it contains `tool_calls`, dispatches each call to the matching
     Python function in TOOL_REGISTRY.
  3. Wraps each result in a ToolMessage and appends it to state["messages"].
  4. Returns {} if there are no tool calls (signals the graph to move on).

The graph is wired to loop back to the LLM node as long as this node returns
new messages — emulating the classic Thought → Act → Observe cycle.

Why manual?
  Using LangChain's ToolNode hides the dispatch protocol. Implementing it
  manually proves understanding of the raw tool_calls / ToolMessage wire format
  and makes the control flow fully transparent.
"""
from __future__ import annotations

import json
import time

from langchain_core.messages import ToolMessage

from src.tools.registry import TOOL_REGISTRY
from src.utils.logging import get_logger

log = get_logger(__name__)


def tool_executor_node(state: dict) -> dict:
    """
    Parse tool_calls from the last LLM message, execute them, and
    return ToolMessage objects wrapped in a messages state update.

    Returns {} if the last message has no tool_calls (pipeline exits loop).
    """
    messages  = state.get("messages", [])
    thread_id = state.get("thread_id", "?")

    if not messages:
        return {}

    last_msg = messages[-1]

    # Check for tool_calls — different LLM providers put them in different spots
    tool_calls = getattr(last_msg, "tool_calls", None) or (
        last_msg.additional_kwargs.get("tool_calls")
        if hasattr(last_msg, "additional_kwargs")
        else None
    )

    if not tool_calls:
        log.info("tool_executor.no_calls", thread_id=thread_id)
        return {}

    log.info(
        "tool_executor.start",
        thread_id=thread_id,
        tools=[tc.get("name", tc.get("function", {}).get("name", "?")) for tc in tool_calls],
    )

    new_messages: list[ToolMessage] = []

    for tc in tool_calls:
        t0 = time.monotonic()

        # ── Normalise the tool_call payload across providers ──────────────────
        # OpenAI / Groq format: {"id": ..., "name": ..., "args": {...}}
        # Some providers wrap it: {"id": ..., "function": {"name": ..., "arguments": "..."}}
        if "function" in tc:
            call_id   = tc.get("id", "")
            tool_name = tc["function"]["name"]
            raw_args  = tc["function"].get("arguments", "{}")
            args      = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        else:
            call_id   = tc.get("id", "")
            tool_name = tc.get("name", "")
            args      = tc.get("args", {})

        # ── Dispatch ──────────────────────────────────────────────────────────
        fn = TOOL_REGISTRY.get(tool_name)
        if fn is None:
            result = {"error": f"Unknown tool '{tool_name}'"}
            log.warning("tool_executor.unknown_tool", tool=tool_name)
        else:
            try:
                result = fn(**args)
                # Pydantic models → dict for JSON serialisation
                if hasattr(result, "model_dump"):
                    result = result.model_dump()
                elif isinstance(result, list):
                    result = [
                        r.model_dump() if hasattr(r, "model_dump") else r
                        for r in result
                    ]
            except Exception as exc:
                result = {"error": str(exc)}
                log.error("tool_executor.call_error", tool=tool_name, error=str(exc))

        duration_ms = int((time.monotonic() - t0) * 1000)
        log.info(
            "tool_executor.dispatched",
            thread_id=thread_id,
            tool=tool_name,
            duration_ms=duration_ms,
            success="error" not in result if isinstance(result, dict) else True,
        )

        new_messages.append(
            ToolMessage(
                content=json.dumps(result, default=str),
                tool_call_id=call_id,
            )
        )

    return {"messages": new_messages}

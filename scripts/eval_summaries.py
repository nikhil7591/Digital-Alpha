"""
scripts/eval_summaries.py
──────────────────────────
Offline LLM-as-judge evaluation script.

Rates the quality of city_summary outputs on a 1–5 scale across a set of
canned test cities. Results are printed as a table and optionally saved to
eval_results.json.

Usage:
    python scripts/eval_summaries.py
    python scripts/eval_summaries.py --save

Requires: a real GROQ_API_KEY (or other LLM key) in .env
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Test cities ───────────────────────────────────────────────────────────────
EVAL_CITIES = [
    "Paris",
    "Tokyo",
    "New York",
    "Kyoto",
    "Barcelona",
    "Cape Town",
    "Sydney",
    "Istanbul",
]

JUDGE_PROMPT = """\
You are a travel content quality evaluator.

Rate the following city summary for "{city}" on a scale of 1 to 5 where:
  5 = Excellent: vivid, accurate, covers history/food/landmarks, 150+ words
  4 = Good: informative and engaging, minor gaps
  3 = Adequate: covers basics but lacks detail or vividness
  2 = Poor: sparse, generic, or inaccurate
  1 = Very poor: useless or off-topic

Summary:
{summary}

Respond with JSON only: {{"score": <int 1-5>, "reason": "<one sentence>"}}
"""


def evaluate_city(city: str) -> dict:
    """Run the agent for a city and evaluate the resulting summary."""
    import uuid

    from src.graph import build_graph

    graph  = build_graph()
    result = graph.invoke(
        {"user_query": f"Tell me about {city}"},
        config={"configurable": {"thread_id": str(uuid.uuid4())}},
    )

    resp    = result.get("final_response")
    summary = resp.city_summary if resp else "(No response)"
    source  = resp.source if resp else "error"

    # Judge the summary
    from src.llm import get_llm
    llm     = get_llm()
    prompt  = JUDGE_PROMPT.format(city=city, summary=summary)

    try:
        judge_resp = llm.invoke(prompt)
        parsed     = json.loads(judge_resp.content.strip())
        score      = parsed.get("score", 0)
        reason     = parsed.get("reason", "")
    except Exception as exc:
        score  = 0
        reason = f"Judge error: {exc}"

    return {
        "city":    city,
        "source":  source,
        "score":   score,
        "reason":  reason,
        "summary": summary[:200] + "…" if len(summary) > 200 else summary,
    }


def main() -> None:
    save_flag = "--save" in sys.argv
    results: list[dict] = []

    print(f"Evaluating {len(EVAL_CITIES)} cities…\n")
    print(f"{'City':<15} {'Source':<14} {'Score':<7} Reason")
    print("─" * 80)

    for city in EVAL_CITIES:
        try:
            r = evaluate_city(city)
        except Exception as exc:
            r = {"city": city, "source": "error", "score": 0, "reason": str(exc), "summary": ""}
        results.append(r)
        print(f"{r['city']:<15} {r['source']:<14} {r['score']}/5    {r['reason']}")

    avg = sum(r["score"] for r in results) / len(results)
    print(f"\nAverage score: {avg:.2f}/5")

    if save_flag:
        out = ROOT / "eval_results.json"
        out.write_text(json.dumps(results, indent=2))
        print(f"✓ Saved to {out}")


if __name__ == "__main__":
    main()

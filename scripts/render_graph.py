"""
scripts/render_graph.py
────────────────────────
Generate a PNG topology image of the LangGraph and save it to assets/graph.png.

Usage:
    python scripts/render_graph.py

Requires: graphviz system package  →  brew install graphviz  /  apt install graphviz
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Allow running from the project root
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

os.environ.setdefault("USE_MOCKS", "true")
os.environ.setdefault("GROQ_API_KEY", "dummy")


def main() -> None:
    from src.graph import build_graph

    print("Building graph…")
    graph = build_graph()

    assets_dir = ROOT / "assets"
    assets_dir.mkdir(exist_ok=True)
    out_path = assets_dir / "graph.png"

    print("Rendering PNG…")
    try:
        png_bytes = graph.get_graph().draw_mermaid_png()
        out_path.write_bytes(png_bytes)
        print(f"✓ Saved graph topology to {out_path}")
    except Exception as exc:
        print(f"draw_mermaid_png failed ({exc}), trying draw_png…")
        try:
            png_bytes = graph.get_graph().draw_png()
            out_path.write_bytes(png_bytes)
            print(f"✓ Saved graph topology to {out_path}")
        except Exception as exc2:
            print(f"✗ Could not render PNG: {exc2}")
            print("Tip: install graphviz → brew install graphviz or apt install graphviz")
            sys.exit(1)


if __name__ == "__main__":
    main()

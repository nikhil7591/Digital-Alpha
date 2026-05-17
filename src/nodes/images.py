"""
src/nodes/images.py
────────────────────
Images node — runs in parallel with weather_node.

Calls get_images() (Pexels or curated fallback) and returns a partial state
update. Errors degrade gracefully — the UI hides the gallery section.
"""
from __future__ import annotations

import time

from src.tools.image_tool import get_images
from src.utils.logging import get_logger

log = get_logger(__name__)


def images_node(state: dict) -> dict:
    """
    Fetch 6 travel photos for state["city"].

    Returns: {image_urls}  OR  {image_urls: [], errors: [...]}
    """
    t0        = time.monotonic()
    city      = state.get("city", "")
    thread_id = state.get("thread_id", "?")

    log.info("images.start", thread_id=thread_id, city=city)

    try:
        images    = get_images(city=city, count=6)
        image_urls = [str(img.url) for img in images]

        log.info(
            "images.end",
            thread_id=thread_id,
            city=city,
            count=len(image_urls),
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return {"image_urls": image_urls}

    except Exception as exc:
        log.error("images.error", thread_id=thread_id, city=city, error=str(exc))
        return {
            "image_urls": [],
            "errors": [{
                "node":      "images",
                "code":      "IMAGES_ERROR",
                "msg":       str(exc),
                "retriable": True,
            }],
        }

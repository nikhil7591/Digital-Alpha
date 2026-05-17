"""
app.py  ·  Multi-Modal Travel Assistant  ·  Production UI v3
─────────────────────────────────────────────────────────────
Root cause of v2 bug: indented HTML strings inside f-strings were
being treated as Markdown code blocks (4-space indent rule).

Fix: use st.container(border=True) and native Streamlit widgets for
all structured content. Only use unsafe_allow_html for simple
single-line badge spans — never for multi-line HTML blocks.

Layout
  ┌─ SIDEBAR (260px, static) ──┬─ MAIN AREA ──────────────────┐
  │ Logo                        │ [Query input]    [Run]        │
  │ Active city pill            │ ─────────────────────────────│
  │ New conversation btn        │ HERO: city · badges · stats  │
  │ Quick examples              │ ─────────────────────────────│
  │ Recent history              │ ROW1: Summary │ Weather       │
  │ Mode badge                  │ ─────────────────────────────│
  │                             │ ROW2: Photo gallery           │
  │                             │ ─────────────────────────────│
  │                             │ ROW3: Agent trace (expander)  │
  └─────────────────────────────┴───────────────────────────────┘
"""
from __future__ import annotations

import os
import time
import uuid

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import nest_asyncio
    import asyncio

    try:
        # Try to patch the currently running event loop. Some hosted
        # environments (Streamlit Cloud, uvloop-based loops, or Python 3.14
        # loop implementations) raise a ValueError when nest_asyncio tries to
        # patch them. Catch and ignore any errors so the app can continue.
        loop = None
        try:
            loop = asyncio.get_event_loop()
        except Exception:
            loop = None

        try:
            if loop is not None:
                nest_asyncio.apply(loop)
            else:
                nest_asyncio.apply()
        except Exception:
            # Best-effort: if patching the loop fails, continue without patching.
            pass
    except Exception:
        # Any unexpected errors while handling nest_asyncio should not stop the app.
        pass
except ImportError:
    pass

import pandas as pd
import streamlit as st

from src.graph import build_graph
from src.schemas import TravelResponse

st.set_page_config(
    page_title="Travel Assistant",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ─────────────────────────────────────────────────────────────────────────────
#  CSS — only structural rules; NO data-display HTML is injected
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
#MainMenu,footer,header{visibility:hidden}
.block-container{padding-top:1rem!important;padding-bottom:1rem!important}

/* ── Lock sidebar width ── */
section[data-testid="stSidebar"]{min-width:260px!important;max-width:260px!important;width:260px!important}
section[data-testid="stSidebar"]>div{padding-top:0!important}

/* ── Hide ONLY the collapse arrow INSIDE the sidebar ── */
/* The expand arrow in the main area is NOT hidden — user can always reopen */
section[data-testid="stSidebar"] [data-testid="collapsedControl"]{display:none!important}

/* ── Ensure main content never covers the sidebar ── */
.main .block-container{max-width:100%!important}

/* ── Sidebar logo ── */
.sb-logo{display:flex;align-items:center;gap:10px;padding:16px 14px 12px;border-bottom:1px solid rgba(128,128,128,.15)}
.sb-icon{width:34px;height:34px;border-radius:8px;background:#1a1a2e;display:flex;align-items:center;justify-content:center;font-size:18px;flex-shrink:0}
.sb-title{font-size:14px;font-weight:600;line-height:1.2}
.sb-sub{font-size:10px;opacity:.45;margin-top:1px}

/* ── Active city card ── */
.active-pill{margin:8px 10px 0;padding:8px 12px;border-radius:8px;background:rgba(59,130,246,.08);border:1px solid rgba(59,130,246,.2)}
.active-pill .lbl{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;color:#3b82f6}
.active-pill .val{font-size:14px;font-weight:600;margin-top:2px}

/* ── Sidebar section label ── */
.sb-sec{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;opacity:.4;padding:10px 14px 4px}

/* ── History row ── */
.hist-row{padding:5px 12px;border-bottom:1px solid rgba(128,128,128,.08);font-size:12px}
.hist-row .hq{font-weight:500}
.hist-row .hm{font-size:11px;opacity:.45;margin-top:1px}

/* ── Mode badge ── */
.sb-foot{padding:8px 12px;border-top:1px solid rgba(128,128,128,.12)}
.live{display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:700;padding:3px 10px;border-radius:20px;background:rgba(34,197,94,.1);color:#15803d;border:1px solid rgba(34,197,94,.25)}
.mock{display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:700;padding:3px 10px;border-radius:20px;background:rgba(234,179,8,.1);color:#92400e;border:1px solid rgba(234,179,8,.25)}
.dot{width:6px;height:6px;border-radius:50%;background:currentColor;display:inline-block}

/* ── Inline badges (hero row only) ── */
.badge{display:inline-flex;align-items:center;gap:4px;font-size:11px;font-weight:700;padding:3px 9px;border-radius:20px}
.bv{background:rgba(34,197,94,.1);color:#15803d;border:1px solid rgba(34,197,94,.25)}
.bw{background:rgba(59,130,246,.1);color:#1d4ed8;border:1px solid rgba(59,130,246,.25)}
.bt{background:rgba(128,128,128,.08);color:#6b7280;border:1px solid rgba(128,128,128,.18)}

/* ── Hero city name ── */
.hero-name{font-size:28px;font-weight:700;letter-spacing:-.5px;margin-bottom:6px}

/* ── Card heading ── */
.ch{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;opacity:.4;margin-bottom:8px}

/* ── Forecast rows ── */
.fc-row{display:flex;align-items:center;justify-content:space-between;padding:6px 0;border-bottom:1px solid rgba(128,128,128,.08);font-size:13px}
.fc-row:last-child{border-bottom:none}
.fc-date{font-weight:500;min-width:95px}
.fc-cond{flex:1;text-align:center;font-size:12px;opacity:.6}
.fc-temps{font-weight:700;min-width:72px;text-align:right}
.tmx{color:#ef4444}
.tmn{color:#3b82f6;font-size:11px;font-weight:400;margin-left:4px}

/* ── Trace step ── */
.ts{display:flex;align-items:flex-start;gap:10px;padding:6px 0;border-bottom:1px solid rgba(128,128,128,.08);font-size:13px}
.ts:last-child{border-bottom:none}
.ts .tn{font-weight:600}
.ts .td{font-size:12px;opacity:.55;margin-top:1px}
.tok{color:#15803d}
.twarn{color:#b45309}

/* ── Welcome screen ── */
.welcome{text-align:center;padding:80px 20px;opacity:.35}
.welcome h2{font-size:22px;font-weight:600;margin-bottom:8px}
.welcome p{font-size:14px;line-height:1.7}

/* ── Streamlit widget tweaks ── */
[data-testid="column"]{padding:0 3px!important}
div[data-testid="stMetric"]{background:rgba(128,128,128,.05);border:1px solid rgba(128,128,128,.12);border-radius:8px;padding:8px 12px!important}

/* ── Show a small "open sidebar" hint when sidebar is collapsed ── */
[data-testid="collapsedControl"]{
  background:rgba(59,130,246,.12)!important;
  border-radius:0 8px 8px 0!important;
  border:1px solid rgba(59,130,246,.3)!important;
  color:#1d4ed8!important;
}
[data-testid="collapsedControl"]:hover{background:rgba(59,130,246,.22)!important}
</style>
""", unsafe_allow_html=True)

# JS: auto-reopen sidebar if it somehow gets collapsed
st.markdown("""
<script>
(function() {
  function ensureOpen() {
    var sb = document.querySelector('section[data-testid="stSidebar"]');
    if (!sb) return;
    var isCollapsed = sb.getAttribute('aria-expanded') === 'false'
                   || sb.style.width === '0px'
                   || sb.classList.contains('st-emotion-cache-hidden');
    if (isCollapsed) {
      var btn = document.querySelector('[data-testid="collapsedControl"]');
      if (btn) btn.click();
    }
  }
  // Check on load and whenever DOM changes
  document.addEventListener('DOMContentLoaded', ensureOpen);
  var mo = new MutationObserver(function(m) {
    m.forEach(function(rec) {
      if (rec.target && rec.target.getAttribute &&
          rec.target.getAttribute('data-testid') === 'stSidebar') {
        ensureOpen();
      }
    });
  });
  mo.observe(document.body, {attributes:true, subtree:true, attributeFilter:['aria-expanded','style','class']});
})();
</script>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
#  Session state
# ─────────────────────────────────────────────────────────────────────────────

def _init() -> None:
    if "graph" not in st.session_state:
        with st.spinner("⚙️ Loading agent (first run downloads ~80 MB embeddings)…"):
            st.session_state.graph = build_graph()
    defaults = {
        "thread_id":          str(uuid.uuid4()),
        "history":            [],
        "last_resp":          None,
        "last_errors":        [],
        "last_trace":         [],
        "last_duration":      0.0,
        "last_location_type": "city",
        "pending_query":      None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ─────────────────────────────────────────────────────────────────────────────
#  Static sidebar
# ─────────────────────────────────────────────────────────────────────────────

def _sidebar() -> None:
    with st.sidebar:

        # Logo
        st.markdown(
            '<div class="sb-logo">'
            '<div class="sb-icon">🧭</div>'
            '<div><div class="sb-title">Travel Assistant</div>'
            '<div class="sb-sub">Groq · LangGraph · Open-Meteo</div></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # Active city
        resp: TravelResponse | None = st.session_state.last_resp
        if resp:
            st.markdown(
                f'<div class="active-pill">'
                f'<div class="lbl">📍 Active city</div>'
                f'<div class="val">{resp.city}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # New conversation
        st.markdown('<div class="sb-sec">Conversation</div>', unsafe_allow_html=True)
        if st.button("＋  New conversation", key="btn_new", use_container_width=True):
            st.session_state.thread_id    = str(uuid.uuid4())
            st.session_state.history      = []
            st.session_state.last_resp    = None
            st.session_state.last_errors  = []
            st.session_state.last_trace   = []
            st.session_state.pending_query = None
            st.rerun()

        # Quick examples
        st.markdown('<div class="sb-sec">Quick examples</div>', unsafe_allow_html=True)
        examples = [
            ("🗼", "Tell me about Paris"),
            ("⛩️",  "Tell me about Tokyo"),
            ("🗽", "What's New York like?"),
            ("🏯", "Tell me about Kyoto"),
            ("🌆", "Tell me about Barcelona"),
            ("🌤️", "What's the weather this week?"),
            ("📸", "Show me photos of Rome"),
        ]
        for icon, label in examples:
            if st.button(f"{icon}  {label}", key=f"ex__{label}", use_container_width=True):
                st.session_state.pending_query = label
                st.rerun()

        # Recent queries
        history: list[dict] = st.session_state.history
        if history:
            st.markdown('<div class="sb-sec">Recent queries</div>', unsafe_allow_html=True)
            for item in reversed(history[-5:]):
                icon = "📚" if item.get("source") == "vector_store" else "🌐"
                q    = item["query"][:40] + ("…" if len(item["query"]) > 40 else "")
                st.markdown(
                    f'<div class="hist-row"><div class="hq">{q}</div>'
                    f'<div class="hm">{icon} {item.get("city","")}</div></div>',
                    unsafe_allow_html=True,
                )

        # Mode badge (pinned to bottom)
        st.write("")  # spacer
        is_mock = os.getenv("USE_MOCKS", "false").lower() == "true"
        cls, label = ("mock", "🟡 Mock mode") if is_mock else ("live", "🟢 Live mode")
        st.markdown(
            f'<div class="sb-foot"><span class="{cls}"><span class="dot"></span> {label}</span></div>',
            unsafe_allow_html=True,
        )


# ─────────────────────────────────────────────────────────────────────────────
#  Graph invocation
# ─────────────────────────────────────────────────────────────────────────────

def _run(query: str) -> tuple[TravelResponse | None, list[dict], list[dict], float, str]:
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}

    status_box = st.empty()
    status_box.info("⏳ Routing query and fetching data…")
    t0 = time.monotonic()

    try:
        result = st.session_state.graph.invoke({"user_query": query}, config=cfg)
    except Exception as exc:
        status_box.empty()
        return None, [{"node": "graph", "code": "GRAPH_ERROR", "msg": str(exc)}], [], 0.0, "city"

    duration = time.monotonic() - t0
    status_box.empty()

    resp   = result.get("final_response")
    errors = result.get("errors", [])
    route         = result.get("route", "web")
    city          = result.get("city", "?")
    location_type = result.get("location_type", "city")

    trace: list[dict] = [
        {"node": "Router",
         "detail": f"Location: {city} ({location_type}) · Route: {route.replace('_', ' ')}",
         "ok": True},
    ]

    if route == "vector":
        chunks = len(result.get("retrieved_chunks", []))
        trace.append({"node": "Vector retrieve",
                       "detail": f"{chunks} chunk(s) from ChromaDB, summarised by LLM",
                       "ok": chunks > 0})
    elif route == "web":
        trace.append({"node": "Web search (DuckDuckGo)",
                       "detail": f"Search for {city}, condensed by LLM",
                       "ok": bool(result.get("city_summary"))})
    else:
        trace.append({"node": "Follow-up shortcut",
                       "detail": "Skipped summary + images — re-used cached context",
                       "ok": True})

    w_days = result.get("weather_forecast") or []
    trace.append({"node": "Weather node (parallel)",
                   "detail": f"{len(w_days)} days from Open-Meteo" if w_days else "Fetch failed",
                   "ok": bool(w_days)})

    imgs = result.get("image_urls") or []
    trace.append({"node": "Images node (parallel)",
                   "detail": f"{len(imgs)} photos (Pexels / fallback)" if imgs else "Fetch failed",
                   "ok": bool(imgs)})

    trace.append({"node": "Output builder",
                   "detail": "TravelResponse validated ✓" if resp else "Fallback used",
                   "ok": bool(resp)})

    return resp, errors, trace, duration, location_type


# ─────────────────────────────────────────────────────────────────────────────
#  Render helpers  — all native Streamlit; only badge spans use HTML
# ─────────────────────────────────────────────────────────────────────────────

def _location_icon(location_type: str) -> str:
    """Return an appropriate emoji for each location type."""
    return {
        "country":  "🌍",
        "state":    "🗺️",
        "region":   "🏔️",
        "district": "📍",
        "landmark": "🏛️",
        "city":     "🏙️",
    }.get(location_type, "📍")


def _render_hero(resp: TravelResponse, duration: float,
                 location_type: str = "city") -> None:
    """Location name, type badge, source badge, timing, and 3 quick-stat metrics."""
    col_info, col_stats = st.columns([3, 2], gap="medium")

    with col_info:
        icon = _location_icon(location_type)
        st.markdown(f'<div class="hero-name">{icon} {resp.city}</div>',
                    unsafe_allow_html=True)
        badge_cls   = "bv" if resp.source == "vector_store" else "bw"
        badge_label = "📚 Vector store" if resp.source == "vector_store" else "🌐 Web search"
        ts_str      = resp.generated_at.strftime("%H:%M UTC")
        type_label  = location_type.capitalize()
        st.markdown(
            f'<span class="badge bt">{type_label}</span>&nbsp;'
            f'<span class="badge {badge_cls}">{badge_label}</span>&nbsp;'
            f'<span class="badge bt">⏱ {duration:.1f}s</span>&nbsp;'
            f'<span class="badge bt">🕐 {ts_str}</span>',
            unsafe_allow_html=True,
        )

    with col_stats:
        today_max = f"{resp.weather_forecast[0].temp_max_c:.0f} °C" if resp.weather_forecast else "—"
        c1, c2, c3 = st.columns(3)
        c1.metric("Today", today_max)
        c2.metric("Days",  len(resp.weather_forecast))
        c3.metric("Photos", len(resp.image_urls))


def _render_summary(resp: TravelResponse, location_type: str = "city") -> None:
    """About-the-location card using st.container for border."""
    label = {
        "country": "📖 About the country",
        "state":   "📖 About the state",
        "region":  "📖 About the region",
        "city":    "📖 About the city",
    }.get(location_type, "📖 About this destination")
    with st.container(border=True):
        st.markdown(f'<p class="ch">{label}</p>', unsafe_allow_html=True)
        st.markdown(resp.city_summary)


def _render_weather(resp: TravelResponse) -> None:
    """7-day forecast card using native Streamlit elements."""
    with st.container(border=True):
        st.markdown('<p class="ch">🌤 7-day forecast</p>', unsafe_allow_html=True)

        if not resp.weather_forecast:
            st.caption("Weather data unavailable.")
            return

        # Forecast rows — one st.markdown per row avoids the indentation code-block bug
        for day in resp.weather_forecast:
            date_str  = day.date.strftime("%a, %b %d")
            cond_str  = day.condition
            temps_str = (
                f'<span class="tmx">{day.temp_max_c:.0f}°</span>'
                f'<span class="tmn">{day.temp_min_c:.0f}°</span>'
            )
            # Single-line HTML — safe from Markdown code-block interpretation
            st.markdown(
                f'<div class="fc-row">'
                f'<span class="fc-date">{date_str}</span>'
                f'<span class="fc-cond">{cond_str}</span>'
                f'<span class="fc-temps">{temps_str}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        st.divider()

        # Line chart
        df = pd.DataFrame([d.model_dump() for d in resp.weather_forecast])
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        st.line_chart(
            df[["temp_min_c", "temp_max_c"]].rename(
                columns={"temp_min_c": "Min °C", "temp_max_c": "Max °C"}
            ),
            color=["#3b82f6", "#ef4444"],
            height=150,
            use_container_width=True,
        )

        # Avg humidity + wind
        avg_hum  = sum(d.humidity_pct for d in resp.weather_forecast) / len(resp.weather_forecast)
        avg_wind = sum(d.wind_kph     for d in resp.weather_forecast) / len(resp.weather_forecast)
        m1, m2 = st.columns(2)
        m1.metric("Avg humidity", f"{avg_hum:.0f} %")
        m2.metric("Avg wind",     f"{avg_wind:.0f} km/h")


def _render_gallery(resp: TravelResponse) -> None:
    """3-column photo gallery using native st.image()."""
    st.markdown('<p class="ch">📸 Photo gallery</p>', unsafe_allow_html=True)

    if not resp.image_urls:
        st.caption("No photos available.")
        return

    urls = resp.image_urls[:6]
    cols = st.columns(3, gap="small")
    for i, url in enumerate(urls):
        with cols[i % 3]:
            try:
                st.image(url, width="stretch")
            except Exception:
                st.caption("⚠ Image unavailable")


def _render_trace(trace: list[dict], errors: list[dict]) -> None:
    """Agent trace inside a collapsible expander."""
    with st.expander("🔍 Agent trace", expanded=False):
        for step in trace:
            icon = "✅" if step["ok"] else "⚠️"
            cls  = "tok" if step["ok"] else "twarn"
            # Single-line HTML per step — no indentation issue
            st.markdown(
                f'<div class="ts">'
                f'<span class="{cls}" style="font-size:15px">{icon}</span>'
                f'<div><div class="tn">{step["node"]}</div>'
                f'<div class="td">{step["detail"]}</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        if errors:
            st.markdown("**Non-fatal errors**")
            st.json(errors)


def _render_result(resp: TravelResponse, errors: list[dict],
                   trace: list[dict], duration: float,
                   location_type: str = "city") -> None:

    # Partial-result banner
    if [e for e in errors if e.get("node") != "graph"]:
        st.warning(
            f"⚠️ Partial result — {len(errors)} tool(s) had errors. "
            "Some sections show fallback data. See Agent trace for details.",
            icon="🟠",
        )

    # Hero
    _render_hero(resp, duration, location_type)
    st.divider()

    # Row 1: summary | weather
    col_l, col_r = st.columns(2, gap="medium")
    with col_l:
        _render_summary(resp, location_type)
    with col_r:
        _render_weather(resp)

    st.divider()

    # Row 2: gallery
    _render_gallery(resp)
    st.divider()

    # Row 3: trace
    _render_trace(trace, errors)


def _render_welcome() -> None:
    st.markdown(
        '<div class="welcome">'
        '<h2>🌍 Where do you want to go?</h2>'
        '<p>Type a city above or pick an example from the sidebar.<br><br>'
        '<em>Paris · Tokyo · New York</em> have rich local data.<br>'
        'Any other city is fetched live from the web.</p>'
        '</div>',
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    _init()
    _sidebar()

    # ── Query bar ─────────────────────────────────────────────────────────────
    col_q, col_btn = st.columns([6, 1], gap="small")
    with col_q:
        typed = st.text_input(
            "query",
            value=st.session_state.get("pending_query") or "",
            placeholder='e.g. "Tell me about Kyoto"  or  "next week forecast"',
            key="_qfield",
            label_visibility="collapsed",
        )
    with col_btn:
        clicked = st.button("🚀 Run", type="primary", use_container_width=True)

    # ── Resolve query ──────────────────────────────────────────────────────────
    query: str | None = None
    if st.session_state.pending_query:
        query = st.session_state.pending_query
        st.session_state.pending_query = None
    elif clicked and typed.strip():
        query = typed.strip()

    # ── Execute ────────────────────────────────────────────────────────────────
    if query:
        resp, errors, trace, duration, loc_type = _run(query)

        if resp is None:
            st.error(
                "🔴 Agent failed. Check your `GROQ_API_KEY` or run "
                "with `USE_MOCKS=true`.",
                icon="⛔",
            )
            if errors:
                with st.expander("Error details"):
                    st.json(errors)
        else:
            st.session_state.last_resp          = resp
            st.session_state.last_errors        = errors
            st.session_state.last_trace         = trace
            st.session_state.last_duration      = duration
            st.session_state.last_location_type = loc_type
            st.session_state.history.append({
                "query":         query,
                "city":          resp.city,
                "source":        resp.source,
                "location_type": loc_type,
            })
            _render_result(resp, errors, trace, duration, loc_type)

    elif st.session_state.last_resp:
        # Re-render last result on widget interaction without re-running graph
        _render_result(
            st.session_state.last_resp,
            st.session_state.last_errors,
            st.session_state.last_trace,
            st.session_state.last_duration,
            st.session_state.get("last_location_type", "city"),
        )
    else:
        _render_welcome()


if __name__ == "__main__":
    main()

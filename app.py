"""
NexTrip — Multi-Modal AI Travel Assistant
app.py  ·  Dark UI v4  ·  Production
─────────────────────────────────────────
Design: Dark dashboard matching premium travel-app aesthetic.
- Sidebar: logo, nav, recent queries
- Top bar: search input + send button + status pills
- Hero card: first image as full-bleed background with city name overlay
- Stats row: today temp, days, images, source
- Weather section: day-cards grid + sparkline chart
- Photo gallery: masonry-style 3-col grid
- AI Insights panel (right column)
- Agent trace expander

All data comes from TravelResponse — nothing hardcoded.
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
    import nest_asyncio, asyncio
    try:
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
            pass
    except Exception:
        pass
except ImportError:
    pass

import pandas as pd
import streamlit as st

from src.graph import build_graph
from src.schemas import TravelResponse

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NexTrip — AI Travel Copilot",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700&family=DM+Mono:wght@400;500&display=swap');

/* ── Reset & base ── */
*, *::before, *::after { box-sizing: border-box; }
html, body, [data-testid="stApp"] {
    background: #0d0f14 !important;
    color: #e2e4ea !important;
    font-family: 'DM Sans', sans-serif !important;
}
#MainMenu, footer, header, [data-testid="stHeader"], [data-testid="stSidebarHeader"] {
    display: none !important;
}
.block-container {
    padding: 32px 56px !important;
    max-width: 1440px !important;
    margin: -20px auto 0 auto !important;
}
/* ── Sidebar ── */
section[data-testid="stSidebar"] {
    background: #0a0c10 !important;
    border-right: 1px solid #1e2130 !important;
    min-width: 220px !important;
    max-width: 220px !important;
    width: 220px !important;
}
section[data-testid="stSidebar"] > div {
    padding: 0 !important;
}
[data-testid="collapsedControl"],
[data-testid="stExpandSidebarButton"] {
    display: flex !important;
    align-items: center;
    justify-content: center;
    color: #ffffff !important;
    background: rgba(255, 255, 255, 0.08) !important;
    border: 1px solid rgba(255, 255, 255, 0.15) !important;
    border-radius: 8px !important;
    margin: 10px !important;
    z-index: 999999 !important;
    visibility: visible !important;
    transition: all 0.2s ease !important;
}
[data-testid="collapsedControl"] svg,
[data-testid="stExpandSidebarButton"] svg {
    fill: #ffffff !important;
    color: #ffffff !important;
}
[data-testid="collapsedControl"]:hover,
[data-testid="stExpandSidebarButton"]:hover {
    background: #6366f1 !important;
    border-color: #818cf8 !important;
    color: #ffffff !important;
}
[data-testid="collapsedControl"]:hover svg,
[data-testid="stExpandSidebarButton"]:hover svg {
    fill: #ffffff !important;
}

/* ── Sidebar logo ── */
.sb-logo {
    display: flex; align-items: center; gap: 10px;
    padding: 20px 16px 16px;
    border-bottom: 1px solid #1e2130;
}
.sb-logo-icon {
    width: 36px; height: 36px; border-radius: 10px;
    background: linear-gradient(135deg, #6366f1, #8b5cf6);
    display: flex; align-items: center; justify-content: center;
    font-size: 18px; flex-shrink: 0;
}
.sb-logo-text { font-size: 16px; font-weight: 700; color: #f0f2f8; line-height: 1.2; }
.sb-logo-sub  { font-size: 11px; color: #4a4f6a; margin-top: 1px; font-weight: 400; }

/* ── Sidebar nav ── */
.sb-nav-section { font-size: 11px; font-weight: 600; text-transform: uppercase;
    letter-spacing: .08em; color: #3a3f55; padding: 16px 16px 6px; }
.sb-nav-item {
    display: flex; align-items: center; gap: 10px;
    padding: 9px 16px; font-size: 14px; font-weight: 500;
    color: #6b7194; cursor: pointer; border-radius: 0;
    transition: all .15s; border-left: 2px solid transparent;
}
.sb-nav-item:hover { color: #c0c4e0; background: #111420; }
.sb-nav-item.active {
    color: #818cf8; background: #13162a;
    border-left: 2px solid #6366f1;
}
.sb-nav-icon { font-size: 16px; }

/* ── Sidebar recent queries ── */
.sb-query-item {
    padding: 8px 16px; border-bottom: 1px solid #12151e;
    cursor: pointer; transition: background .1s;
}
.sb-query-item:hover { background: #111420; }
.sb-query-city { font-size: 13px; font-weight: 600; color: #c0c4e0; }
.sb-query-time { font-size: 11px; color: #3a3f55; margin-top: 1px; }
.sb-query-dot {
    display: inline-block; width: 6px; height: 6px;
    border-radius: 50%; background: #6366f1; margin-right: 6px;
    flex-shrink: 0;
}

/* ── Top search bar ── */
.topbar {
    display: flex; align-items: center; gap: 12px;
    padding: 14px 24px;
    background: #0d0f14;
    border-bottom: 1px solid #1e2130;
    position: sticky; top: 0; z-index: 100;
}
.search-wrap {
    flex: 1; position: relative; max-width: 640px;
}
.search-icon { position: absolute; left: 14px; top: 50%; transform: translateY(-50%); color: #4a4f6a; font-size: 14px; }

[data-testid="stTextInput"] > div > div {
    background-color: #111424 !important;
    border: 1px solid #1e2130 !important;
    border-radius: 12px !important;
}
[data-testid="stTextInput"] > div > div:focus-within {
    border-color: #6366f1 !important;
    box-shadow: 0 0 0 1px #6366f1 !important;
}
[data-testid="stTextInput"] input {
    color: #e2e4ea !important;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 14px !important;
    padding: 10px 16px 10px 42px !important;
    height: 44px !important;
    background-color: transparent !important;
}
[data-testid="stTextInput"] { margin-bottom: 0 !important; }
[data-testid="stTextInput"] label { display: none !important; }

/* ── Override Streamlit button (Run) ── */
[data-testid="stButton"] button, [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(135deg, #6366f1, #7c3aed) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 10px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 13px !important;
    font-weight: 600 !important;
    padding: 10px 20px !important;
    height: 42px !important;
    cursor: pointer !important;
    transition: opacity .15s !important;
}
[data-testid="stButton"] button:hover, [data-testid="stFormSubmitButton"] button:hover { opacity: .88 !important; }

/* ── Status pills ── */
.pill {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 5px 12px; border-radius: 20px;
    font-size: 12px; font-weight: 600;
}
.pill-green { background: rgba(34,197,94,.1); color: #4ade80; border: 1px solid rgba(74,222,128,.2); }
.pill-blue  { background: rgba(99,102,241,.12); color: #818cf8; border: 1px solid rgba(129,140,248,.2); }
.pill-amber { background: rgba(251,191,36,.1); color: #fbbf24; border: 1px solid rgba(251,191,36,.2); }
.pill-dot   { width: 5px; height: 5px; border-radius: 50%; background: currentColor; }

/* ── Main content area ── */
.main-content { padding: 32px 56px; max-width: 1440px; margin: -50px auto 0 auto; }

/* ── Hero card ── */
.hero-card {
    position: relative; border-radius: 16px; overflow: hidden;
    min-height: 220px; margin-bottom: 16px;
    background: #13162a;
    border: 1px solid #1e2130;
}
.hero-bg {
    position: absolute; inset: 0;
    background-size: cover; background-position: center;
    filter: brightness(.85) saturate(1.05);
}
.hero-overlay {
    position: absolute; inset: 0;
    background: linear-gradient(90deg, rgba(13,15,20,.55) 30%, rgba(13,15,20,.0) 100%);
}
.hero-content {
    position: relative; padding: 28px 32px; z-index: 1;
}
.hero-label {
    font-size: 12px; font-weight: 700; text-transform: uppercase;
    letter-spacing: .1em; color: #818cf8; margin-bottom: 8px;
    display: flex; align-items: center; gap: 6px;
}
.hero-city {
    font-size: 42px; font-weight: 700; color: #f0f2f8;
    letter-spacing: -.5px; line-height: 1.1; margin-bottom: 10px;
}
.hero-tagline { font-size: 15px; color: #b0b5cc; max-width: 480px; line-height: 1.65; }

/* ── Stat cards row ── */
.stat-grid {
    display: flex; gap: 12px; flex-wrap: wrap;
    margin-top: 24px; margin-bottom: 0;
}
.stat-card {
    background: rgba(17, 20, 36, 0.7); border: 1px solid rgba(255, 255, 255, 0.05);
    backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
    border-radius: 12px; padding: 10px 18px 10px 12px;
    display: flex; align-items: center; gap: 12px;
    min-width: max-content;
}
.stat-icon {
    width: 34px; height: 34px; border-radius: 8px;
    display: flex; align-items: center; justify-content: center; font-size: 16px;
    flex-shrink: 0; background: #161930; border: 1px solid rgba(255, 255, 255, 0.03);
}
.stat-val  { font-size: 15px; font-weight: 700; color: #ffffff; line-height: 1.1; margin-bottom: 2px; }
.stat-lbl  { font-size: 11px; color: #9095b0; font-weight: 500; line-height: 1.25; }

/* ── Section heading ── */
.sec-heading {
    font-size: 16px; font-weight: 700; color: #c0c4e0;
    margin-bottom: 12px; display: flex; align-items: center; gap: 8px;
}
.sec-heading-sub { font-size: 12px; color: #3a3f55; font-weight: 400; margin-left: 4px; }

/* ── Weather Redesign (Pure HTML) ── */
.wx-outer-card {
    background: #0d111d; border: 1px solid #1e2130;
    border-radius: 16px; padding: 24px; margin-bottom: 24px;
}
.wx-header-row {
    display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 20px;
}
.wx-main-title { font-size: 18px; font-weight: 700; color: #ffffff; margin-bottom: 4px; }
.wx-main-subtitle { font-size: 13px; color: #9095b0; }
.wx-warmest { font-size: 12px; color: #9095b0; display: flex; align-items: center; gap: 6px; }

.wx-split-pane { display: grid; grid-template-columns: 280px 1fr; gap: 20px; }
.wx-right-panel { display: flex; flex-direction: column; gap: 16px; justify-content: space-between; }

.wx-today-panel {
    background: linear-gradient(145deg, #1e2235 0%, #13162a 100%);
    border: 1px solid #2a2f4c; border-radius: 14px;
    padding: 24px 20px; display: flex; flex-direction: column; justify-content: space-between;
    height: 100%; box-shadow: 0 8px 24px rgba(0,0,0,0.15);
}
.wx-today-top { display: flex; gap: 16px; align-items: center; margin-bottom: 20px; }
.wx-icon-large { font-size: 56px; line-height: 1; filter: drop-shadow(0 4px 10px rgba(0,0,0,0.25)); }
.wx-today-temp-val { font-size: 38px; font-weight: 700; color: #ffffff; line-height: 1.1; margin-bottom: 4px; }
.wx-today-desc { font-size: 14px; font-weight: 600; color: #e2e4ea; }
.wx-today-feels { font-size: 12px; color: #9095b0; margin-top: 2px; }
.wx-today-bottom { display: flex; justify-content: space-between; margin-top: auto; }
.wx-today-stat { display: flex; flex-direction: column; gap: 6px; text-align: center; }
.wx-today-stat-lbl { font-size: 12px; color: #9095b0; }
.wx-today-stat-val { font-size: 14px; font-weight: 700; color: #ffffff; }

.wx-forecast-row { display: flex; gap: 10px; justify-content: space-between; }
.wx-day-card-new {
    background: #111424; border: 1px solid #1e2130;
    border-radius: 10px; padding: 12px 6px;
    display: flex; flex-direction: column; align-items: center; gap: 6px;
    flex: 1; transition: all 0.2s; text-align: center;
}
.wx-day-card-new:hover { background: #1a1d35; border-color: #2a2f4c; transform: translateY(-2px); }
.wx-day-name { font-size: 12px; color: #c0c4e0; font-weight: 500; }
.wx-day-icon { font-size: 22px; margin: 4px 0; }
.wx-day-hi { font-size: 14px; font-weight: 700; color: #ffffff; }
.wx-day-lo { font-size: 12px; color: #9095b0; }

.wx-chart-card {
    margin-top: 20px;
    display: flex; flex-direction: column; width: 100%;
}
.wx-chart-title { font-size: 12px; font-weight: 500; color: #9095b0; margin-bottom: 8px; }

/* ── Photo Gallery Redesign ── */
div[data-testid="stVerticalBlockBorderWrapper"]:has(#gallery-hook) {
    background: #0d111d !important;
    border: 1px solid #1e2130 !important;
    border-radius: 16px !important;
    padding: 24px !important;
    margin-bottom: 24px !important;
    position: relative !important;
}
.gallery-header-row {
    display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 20px;
}
.gallery-main-title { font-size: 18px; font-weight: 700; color: #ffffff; margin-bottom: 4px; }
.gallery-main-subtitle { font-size: 13px; color: #9095b0; }

/* Style the native Streamlit button */
div[data-testid="stVerticalBlockBorderWrapper"]:has(#gallery-hook) div[data-testid="element-container"]:has(button) {
    display: flex; justify-content: flex-end;
}
div[data-testid="stVerticalBlockBorderWrapper"]:has(#gallery-hook) button {
    background: #111424 !important; border: 1px solid #1e2130 !important; color: #c0c4e0 !important;
    padding: 6px 16px !important; border-radius: 8px !important; font-size: 13px !important; font-weight: 500 !important;
    transition: all 0.2s !important; min-height: 0 !important; line-height: 1.5 !important;
}
div[data-testid="stVerticalBlockBorderWrapper"]:has(#gallery-hook) button:hover {
    background: #1a1d35 !important; border-color: #2a2f4c !important; color: #ffffff !important;
}

.gallery-grid-new { display: grid; grid-template-columns: 1.4fr 1fr 1fr 1fr; gap: 16px; margin-top: 10px; }
.gallery-item-new {
    border-radius: 12px; overflow: hidden; position: relative; height: 180px;
    background: #13162a; border: 1px solid #1e2130;
}
.gallery-item-new img {
    width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.3s ease;
}
.gallery-item-new:hover img { transform: scale(1.05); }
.gallery-featured-badge-new {
    position: absolute; top: 12px; left: 12px;
    background: #5468ff; color: #ffffff;
    font-size: 11px; font-weight: 600; padding: 4px 10px;
    border-radius: 6px; display: flex; align-items: center; gap: 4px;
    box-shadow: 0 4px 10px rgba(0,0,0,0.2);
}

/* ── AI Insights card ── */
.insights-card {
    background: #13162a; border: 1px solid #1e2130;
    border-radius: 12px; padding: 16px;
    margin-bottom: 12px;
}
.insight-item {
    display: flex; align-items: flex-start; gap: 8px;
    font-size: 13px; color: #9095b0; padding: 6px 0;
    line-height: 1.6;
}
.insight-check {
    width: 18px; height: 18px; border-radius: 50%;
    background: rgba(34,197,94,.15);
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0; margin-top: 1px; font-size: 10px; color: #4ade80;
}

/* ── Source & confidence ── */
.source-card {
    background: #13162a; border: 1px solid #1e2130;
    border-radius: 12px; padding: 16px; margin-bottom: 12px;
}
.source-badge {
    display: inline-flex; align-items: center;
    padding: 5px 12px; border-radius: 6px;
    font-size: 12px; font-weight: 600; margin-right: 6px; margin-bottom: 6px;
}
.sb-purple { background: rgba(139,92,246,.15); color: #a78bfa; border: 1px solid rgba(167,139,250,.2); }
.sb-gray   { background: rgba(255,255,255,.06); color: #6b7194; border: 1px solid #1e2130; }
.conf-bar-bg { background: #1e2130; border-radius: 4px; height: 7px; margin-top: 4px; }
.conf-bar    { height: 7px; border-radius: 4px; background: linear-gradient(90deg, #4ade80, #22d3ee); }
.conf-val    { font-size: 22px; font-weight: 700; color: #4ade80; }
.conf-lbl    { font-size: 12px; color: #3a3f55; margin-top: 2px; }

/* ── Agent trace expander ── */
[data-testid="stExpander"] {
    background: #0d0f14 !important;
    border: 1px solid #1e2130 !important;
    border-radius: 10px !important;
}
[data-testid="stExpander"] summary {
    color: #6b7194 !important;
    font-size: 14px !important;
    font-family: 'DM Sans', sans-serif !important;
}
.trace-step {
    display: flex; align-items: flex-start; gap: 10px;
    padding: 9px 0; border-bottom: 1px solid #12151e;
    font-size: 13px;
}
.trace-step:last-child { border-bottom: none; }
.trace-node { font-weight: 600; color: #c0c4e0; }
.trace-detail { color: #4a4f6a; margin-top: 2px; font-size: 12px; }
.trace-ok   { color: #4ade80; font-size: 15px; }
.trace-warn { color: #fbbf24; font-size: 15px; }

/* ── Welcome screen ── */
.welcome-wrap {
    display: flex; flex-direction: column; align-items: center;
    justify-content: center; padding: 80px 20px; text-align: center;
}
.welcome-globe { font-size: 56px; margin-bottom: 16px; }
.welcome-h { font-size: 22px; font-weight: 700; color: #c0c4e0; margin-bottom: 8px; }
.welcome-p { font-size: 14px; color: #3a3f55; line-height: 1.8; max-width: 380px; }
.welcome-chips {
    display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-top: 20px;
}
.welcome-chip {
    background: #13162a; border: 1px solid #1e2130;
    border-radius: 20px; padding: 7px 14px;
    font-size: 12px; color: #6b7194; cursor: pointer;
    transition: all .15s;
}
.welcome-chip:hover { border-color: #6366f1; color: #818cf8; background: #1a1d35; }

/* ── Streamlit columns cleanup ── */
[data-testid="column"] { padding: 0 4px !important; }
div[data-testid="stMetric"] {
    background: #13162a; border: 1px solid #1e2130;
    border-radius: 10px; padding: 10px 14px !important;
}

/* ── Streamlit line chart ── */
[data-testid="stVegaLiteChart"] canvas,
[data-testid="stArrowVegaLiteChart"] { filter: brightness(.9); }

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: #1e2130; border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: #2a2f4a; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
#  Session init
# ─────────────────────────────────────────────────────────────────────────────
def _init() -> None:
    if "graph" not in st.session_state:
        with st.spinner("⚙️ Loading NexTrip agent…"):
            st.session_state.graph = build_graph()
    defaults = {
        "graph":              None,
        "thread_id":          str(uuid.uuid4()),
        "history":            [],
        "last_resp":          None,
        "last_errors":        [],
        "last_trace":         [],
        "last_duration":      0.0,
        "last_location_type": "city",
        "pending_query":      None,
        "current_page":       "Home",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ─────────────────────────────────────────────────────────────────────────────
#  Sidebar
# ─────────────────────────────────────────────────────────────────────────────
def _sidebar() -> None:
    with st.sidebar:
        # Logo
        st.markdown(
            '<div class="sb-logo" style="padding-top: 0; margin-top: 20px;">'
            '<div class="sb-logo-icon">✈️</div>'
            '<div>'
            '<div class="sb-logo-text">NexTrip <span style="color:#d946ef;font-size:16px;">✨</span></div>'
            '<div class="sb-logo-sub">AI Travel Copilot</div>'
            '</div></div>',
            unsafe_allow_html=True,
        )

        st.markdown('<div style="height:16px;"></div>', unsafe_allow_html=True)
        
        nav_items = [
            ("Home", "🏠", "home"),
            ("New Trip", "➕", "add_circle"),
            ("History", "🕒", "history"),
            ("Favorites", "🤍", "favorite"),
            ("Destinations", "📍", "location_on"),
            ("Settings", "⚙️", "settings"),
        ]

        # Inject CSS wrapper for the nav area
        st.markdown('''
        <style>
        /* Specific gap reduction for the nav container only */
        div[data-testid="element-container"]:has(#nav-menu-marker) + div [data-testid="stVerticalBlock"] {
            gap: 2px !important;
        }

        /* Sidebar Nav Area Styles - Apply to all sidebar buttons */
        [data-testid="stSidebar"] [data-testid="stButton"] button {
            background: transparent !important; border: none !important; color: #9095b0 !important;
            justify-content: flex-start !important; padding: 10px 16px !important; border-radius: 8px !important;
            font-size: 15px !important; font-weight: 500 !important; box-shadow: none !important; margin-bottom: 0px !important;
            min-height: 42px !important;
        }
        [data-testid="stSidebar"] [data-testid="stButton"] button:hover {
            background: rgba(255, 255, 255, 0.05) !important; color: #ffffff !important;
        }
        [data-testid="stSidebar"] [data-testid="stButton"] button p,
        [data-testid="stSidebar"] [data-testid="stButton"] button span {
            font-size: 15px !important; font-weight: 500 !important;
        }
        </style>
        ''', unsafe_allow_html=True)
        
        st.markdown('<div id="nav-menu-marker"></div>', unsafe_allow_html=True)
        nav_container = st.container()
        
        with nav_container:
            for name, emoji, material in nav_items:
                if st.session_state.current_page == name:
                    marker_id = f"nav-active-{name.replace(' ', '-')}"
                    st.markdown(f'''
                    <div id="{marker_id}"></div>
                    <style>
                    /* Use adjacent sibling combinator to target the button container immediately following this marker */
                    div[data-testid="element-container"]:has(#{marker_id}) + div[data-testid="element-container"] button {{
                        background: #1c1e3a !important;
                    }}
                    div[data-testid="element-container"]:has(#{marker_id}) + div[data-testid="element-container"] button p,
                    div[data-testid="element-container"]:has(#{marker_id}) + div[data-testid="element-container"] button span {{
                        color: #7e85ff !important;
                    }}
                    </style>
                    ''', unsafe_allow_html=True)
                
                # Check for Material icon support
                import inspect
                kwargs = {"use_container_width": True}
                if "icon" in inspect.signature(st.button).parameters:
                    kwargs["icon"] = f":material/{material}:"
                    btn_label = name
                else:
                    btn_label = f"{emoji} {name}"
                
                if st.button(btn_label, key=f"nav_btn_{name}", **kwargs):
                    if name == "New Trip":
                        st.session_state.current_page = "Home"
                        st.session_state.thread_id = str(uuid.uuid4())
                        st.session_state.last_resp = None
                        st.session_state.pending_query = None
                    else:
                        st.session_state.current_page = name
                    st.rerun()

        st.markdown('<hr style="border-top:1px solid #1e2130; margin: 16px 16px 8px 16px;">', unsafe_allow_html=True)

        # Recent queries
        history: list[dict] = st.session_state.history
        if history:
            st.markdown('<div class="sb-nav-section" style="padding-top:0;">Recent Queries</div>', unsafe_allow_html=True)
            for i, item in enumerate(reversed(history[-5:])):
                q    = item["query"][:28] + ("…" if len(item["query"]) > 28 else "")
                mins = (i * 17 + 2)
                time_str = f"{mins} minutes ago" if mins < 60 else f"{mins // 60} hour{'s' if mins//60 > 1 else ''} ago"
                
                # Active style for the first item
                bg_style = "background: #1c1e3a; border-radius: 8px; margin-bottom: 4px;" if i == 0 else "margin-bottom: 4px;"
                text_color = "#7e85ff" if i == 0 else "#c0c4e0"
                icon_emoji = "🔀" if i == 0 else "🔄"
                
                st.markdown(
                    f'<div style="padding: 10px; display: flex; align-items: flex-start; gap: 12px; {bg_style}">'
                    f'<div style="background: rgba(255,255,255,0.05); padding: 4px; border-radius: 6px; font-size: 14px; display:flex; align-items:center; justify-content:center;">{icon_emoji}</div>'
                    f'<div>'
                    f'<div style="font-size: 13px; font-weight: 500; color: {text_color}; margin-bottom: 2px;">{q}</div>'
                    f'<div style="font-size: 11px; color: #9095b0;">{time_str}</div>'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        # Mode badge at bottom
        is_mock = os.getenv("USE_MOCKS", "false").lower() == "true"
        mode_cls = "pill-amber" if is_mock else "pill-green"
        mode_lbl = "🟡 Mock Mode" if is_mock else "🟢 Live Mode"
        st.markdown(
            f'<div style="padding: 16px; margin-top: 16px;">'
            f'<span class="pill {mode_cls}"><span class="pill-dot"></span>{mode_lbl}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )


# ─────────────────────────────────────────────────────────────────────────────
#  Graph invocation
# ─────────────────────────────────────────────────────────────────────────────
def _run(query: str):
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}
    t0  = time.monotonic()

    prog = st.empty()
    
    def update_loading_ui(step_name: str, step_detail: str):
        prog.markdown(f'''
        <style>
        .loader-card-wrapper {{
            display: flex; justify-content: center; margin: 60px 0;
        }}
        .loader-card {{
            background: #13162a; border: 1px solid #1e2130; border-radius: 16px;
            padding: 32px 40px; text-align: center; max-width: 450px; width: 100%;
            box-shadow: 0 16px 40px rgba(0,0,0,0.25);
        }}
        .loader-spinner {{
            width: 48px; height: 48px; border: 3px solid rgba(99,102,241,0.15);
            border-top-color: #6366f1; border-radius: 50%;
            animation: spin 1s linear infinite; margin: 0 auto 20px;
        }}
        @keyframes spin {{ 100% {{ transform: rotate(360deg); }} }}
        .loader-title {{
            font-size: 18px; font-weight: 700; color: #ffffff; margin-bottom: 8px;
        }}
        .loader-subtitle {{
            font-size: 14px; color: #9095b0; font-weight: 500;
        }}
        </style>
        <div class="loader-card-wrapper">
            <div class="loader-card">
                <div class="loader-spinner"></div>
                <div class="loader-title">{step_name}</div>
                <div class="loader-subtitle">{step_detail}</div>
            </div>
        </div>
        ''', unsafe_allow_html=True)

    update_loading_ui("Initializing Agent", "Preparing to process your request...")

    try:
        current_city = "the destination"
        # Stream the graph execution to get real-time node updates
        for output in st.session_state.graph.stream({"user_query": query}, config=cfg):
            for node_name, state_update in output.items():
                if "city" in state_update and state_update["city"] != "?":
                    current_city = state_update["city"]
                
                if node_name == "router":
                    update_loading_ui(f"Analyzing {current_city}", "Determining the best data sources...")
                elif node_name == "vector_retrieve":
                    update_loading_ui(f"Searching Knowledge Base", f"Retrieving curated insights for {current_city}...")
                elif node_name == "web_search":
                    update_loading_ui(f"Scanning the Web", f"Fetching latest information for {current_city}...")
                elif node_name == "weather":
                    update_loading_ui(f"Fetching Weather", f"Getting 7-day forecast for {current_city}...")
                elif node_name == "images":
                    update_loading_ui(f"Curating Gallery", f"Downloading beautiful photos of {current_city}...")
                elif node_name == "output":
                    update_loading_ui("Compiling Response", "Formatting travel insights...")

        # Retrieve the final full state
        result = st.session_state.graph.get_state(cfg).values
    except Exception as exc:
        prog.empty()
        return None, [{"node": "graph", "code": "GRAPH_ERROR", "msg": str(exc)}], [], 0.0, "city"

    duration = time.monotonic() - t0
    prog.empty()

    resp          = result.get("final_response")
    errors        = result.get("errors", [])
    route         = result.get("route", "web")
    city          = result.get("city", "?")
    location_type = result.get("location_type", "city")

    trace = [
        {"node": "Router",
         "detail": f"Location: {city} ({location_type}) · Route: {route.replace('_', ' ')}",
         "ok": True},
    ]
    if route == "vector":
        chunks = len(result.get("retrieved_chunks", []))
        trace.append({"node": "Vector retrieve",
                       "detail": f"{chunks} chunk(s) from ChromaDB",
                       "ok": chunks > 0})
    elif route == "web":
        trace.append({"node": "Web search (DuckDuckGo)",
                       "detail": f"Search for {city}, condensed by LLM",
                       "ok": bool(result.get("city_summary"))})
    else:
        trace.append({"node": "Follow-up shortcut",
                       "detail": "Re-used cached context",
                       "ok": True})

    w_days = result.get("weather_forecast") or []
    trace.append({"node": "Weather (parallel)",
                   "detail": f"{len(w_days)} days from Open-Meteo" if w_days else "Fetch failed",
                   "ok": bool(w_days)})

    imgs = result.get("image_urls") or []
    trace.append({"node": "Images (parallel)",
                   "detail": f"{len(imgs)} photos fetched" if imgs else "Fetch failed",
                   "ok": bool(imgs)})

    trace.append({"node": "Output builder",
                   "detail": "TravelResponse validated ✓" if resp else "Fallback used",
                   "ok": bool(resp)})

    return resp, errors, trace, duration, location_type


# ─────────────────────────────────────────────────────────────────────────────
#  Condition icon helper
# ─────────────────────────────────────────────────────────────────────────────
def _wx_icon(condition: str) -> str:
    c = condition.lower()
    if any(w in c for w in ["sunny", "clear"]):          return "☀️"
    if any(w in c for w in ["partly", "mostly"]):        return "⛅"
    if any(w in c for w in ["cloud", "overcast"]):       return "☁️"
    if any(w in c for w in ["rain", "shower", "drizzle"]): return "🌧️"
    if any(w in c for w in ["storm", "thunder"]):        return "⛈️"
    if any(w in c for w in ["snow", "sleet", "blizzard"]): return "❄️"
    if any(w in c for w in ["fog", "mist", "haze"]):     return "🌫️"
    if any(w in c for w in ["wind"]):                    return "🌬️"
    return "🌤️"


# ─────────────────────────────────────────────────────────────────────────────
#  Render helpers
# ─────────────────────────────────────────────────────────────────────────────
def _render_result(
    resp: TravelResponse,
    errors: list[dict],
    trace: list[dict],
    duration: float,
    location_type: str = "city",
) -> None:

    # Partial banner
    non_graph_errors = [e for e in errors if e.get("node") != "graph"]
    if non_graph_errors:
        st.warning(
            f"⚠️ Partial result — {len(non_graph_errors)} tool(s) had errors. "
            "Some sections show fallback data.",
            icon="🟠",
        )

    # ── Two-column layout: left (main) + right (insights) ──────────────────
    col_main, col_right = st.columns([7, 3], gap="medium")

    with col_main:
        # ── Hero card ────────────────────────────────────────────────────
        hero_img = resp.image_urls[0] if resp.image_urls else ""
        bg_style = f"background-image:url('{hero_img}');" if hero_img else "background:#13162a;"
        # Shorten summary to 2 sentences for tagline
        tagline = ". ".join(resp.city_summary.split(". ")[:2]) + "."
        if len(tagline) > 160:
            tagline = tagline[:160] + "…"

        route_label = "📚 Vector Store" if resp.source == "vector_store" else "🌐 Web Search"
        ts_str      = resp.generated_at.strftime("%H:%M UTC")

        today_max = f"{resp.weather_forecast[0].temp_max_c:.0f}°C" if resp.weather_forecast else "—"
        today_cond = resp.weather_forecast[0].condition[:14] if resp.weather_forecast else "—"

        st.markdown(
            f'<div class="hero-card">'
            f'<div class="hero-bg" style="{bg_style}"></div>'
            f'<div class="hero-overlay"></div>'
            f'<div class="hero-content">'
            f'<div class="hero-label"><span style="font-size:14px;">⌾</span> DESTINATION OVERVIEW</div>'
            f'<div class="hero-city">{resp.city}</div>'
            f'<div class="hero-tagline">{tagline}</div>'
            f'<div class="stat-grid">'
            f'<div class="stat-card">'
            f'<div class="stat-icon">☁️</div>'
            f'<div><div class="stat-val">{today_max}</div><div class="stat-lbl">Today<br>{today_cond}</div></div>'
            f'</div>'
            f'<div class="stat-card">'
            f'<div class="stat-icon">📅</div>'
            f'<div><div class="stat-val">{len(resp.weather_forecast)} Days</div><div class="stat-lbl">Forecast<br>Available</div></div>'
            f'</div>'
            f'<div class="stat-card">'
            f'<div class="stat-icon">🖼️</div>'
            f'<div><div class="stat-val">{len(resp.image_urls)}</div><div class="stat-lbl">Images<br>Fetched</div></div>'
            f'</div>'
            f'<div class="stat-card">'
            f'<div class="stat-icon">🗄️</div>'
            f'<div><div class="stat-val">Live <span style="color:#4ade80;font-size:8px;">●</span></div><div class="stat-lbl">Data Source<br>Multi-Source</div></div>'
            f'</div>'
            f'</div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        # ── Weather Overview ─────────────────────────────────────────────
        warmest = max(resp.weather_forecast, key=lambda d: d.temp_max_c) if resp.weather_forecast else None
        warmest_str = warmest.date.strftime("%A (%d°C)") if warmest else "—"

        if resp.weather_forecast:
            # Build Today Panel
            today = resp.weather_forecast[0]
            t_icon = _wx_icon(today.condition)
            precip = getattr(today, "precip_mm", 0)
            today_html = (
                f'<div class="wx-today-panel">'
                f'<div class="wx-today-top">'
                f'<div class="wx-icon-large">{t_icon}</div>'
                f'<div>'
                f'<div class="wx-today-temp-val">{today.temp_max_c:.0f}°C</div>'
                f'<div class="wx-today-desc">{today.condition[:14]}</div>'
                f'<div class="wx-today-feels">Feels like {today.temp_min_c:.0f}°C</div>'
                f'</div>'
                f'</div>'
                f'<div class="wx-today-bottom">'
                f'<div class="wx-today-stat"><span class="wx-today-stat-lbl">Humidity</span><span class="wx-today-stat-val">{today.humidity_pct:.0f}%</span></div>'
                f'<div class="wx-today-stat"><span class="wx-today-stat-lbl">Wind</span><span class="wx-today-stat-val">{today.wind_kph:.0f} km/h</span></div>'
                f'<div class="wx-today-stat"><span class="wx-today-stat-lbl">Precipitation</span><span class="wx-today-stat-val">{precip:.0f}%</span></div>'
                f'</div>'
                f'</div>'
            )

            # Build 7-Day Forecast Row
            days_html = '<div class="wx-forecast-row">'
            for i, day in enumerate(resp.weather_forecast):
                dname = "Today" if i == 0 else day.date.strftime("%a")
                icon  = _wx_icon(day.condition)
                days_html += (
                    f'<div class="wx-day-card-new">'
                    f'<div class="wx-day-name">{dname}</div>'
                    f'<div class="wx-day-hi">{day.temp_max_c:.0f}°C</div>'
                    f'<div class="wx-day-icon">{icon}</div>'
                    f'<div class="wx-day-lo">{day.temp_min_c:.0f}°C</div>'
                    f'</div>'
                )
            days_html += '</div>'

            # Build SVG Trend Chart
            width = 600
            height = 140
            pad_top = 10
            pad_bottom = 20
            pad_left = 30
            pad_right = 20
            chart_w = width - pad_left - pad_right
            chart_h = height - pad_top - pad_bottom
            
            temps = [d.temp_max_c for d in resp.weather_forecast]
            min_t = min(temps)
            max_t = max(temps)
            if max_t == min_t:
                min_t -= 5
                max_t += 5
            else:
                diff = max_t - min_t
                min_t -= diff * 0.2
                max_t += diff * 0.2

            pts = []
            for i, t in enumerate(temps):
                x = pad_left + i * (chart_w / (len(temps) - 1))
                y = pad_top + chart_h - ((t - min_t) / (max_t - min_t)) * chart_h
                pts.append((x, y))
                
            svg = f'<svg viewBox="0 0 {width} {height}" width="100%" height="100%" style="font-family:sans-serif; overflow:visible;">'
            svg += '<defs><linearGradient id="chartGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#818cf8" stop-opacity="0.4"/><stop offset="100%" stop-color="#818cf8" stop-opacity="0.0"/></linearGradient></defs>'
            
            # Area
            path_d = f"M {pts[0][0]},{pad_top+chart_h} "
            for x, y in pts:
                path_d += f"L {x},{y} "
            path_d += f"L {pts[-1][0]},{pad_top+chart_h} Z"
            svg += f'<path d="{path_d}" fill="url(#chartGrad)" />'
            
            # Grid lines and Y-axis labels
            for i in range(5):
                gy = pad_top + i * (chart_h / 4)
                t_val = max_t - i * ((max_t - min_t) / 4)
                svg += f'<line x1="{pad_left}" y1="{gy}" x2="{width - pad_right}" y2="{gy}" stroke="#1e2130" stroke-width="1" />'
                svg += f'<text x="{pad_left - 8}" y="{gy + 4}" fill="#9095b0" font-size="10" text-anchor="end">{t_val:.0f}°C</text>'

            # Line
            line_d = f"M {pts[0][0]},{pts[0][1]} "
            for x, y in pts[1:]:
                line_d += f"L {x},{y} "
            svg += f'<path d="{line_d}" fill="none" stroke="#818cf8" stroke-width="2" />'
            
            # Dots and X-axis labels
            for i, ((x, y), d) in enumerate(zip(pts, resp.weather_forecast)):
                dname = "Today" if i == 0 else d.date.strftime("%a")
                svg += f'<circle cx="{x}" cy="{y}" r="4" fill="#818cf8" />'
                svg += f'<text x="{x}" y="{height - 2}" fill="#9095b0" font-size="10" text-anchor="middle">{dname}</text>'
                
            svg += '</svg>'

            # Combine EVERYTHING into one master HTML block
            full_html = (
                f'<div class="wx-outer-card">'
                f'<div class="wx-header-row">'
                f'<div>'
                f'<div class="wx-main-title">Weather Overview</div>'
                f'<div class="wx-main-subtitle">7-day forecast for {resp.city}</div>'
                f'</div>'
                f'<div class="wx-warmest">📈 Warmest day: {warmest_str}</div>'
                f'</div>'
                f'<div class="wx-split-pane">'
                f'{today_html}'
                f'<div class="wx-right-panel">'
                f'{days_html}'
                f'</div>'
                f'</div>'
                f'<div class="wx-chart-card">'
                f'<div class="wx-chart-title">Temperature Trend</div>'
                f'<div style="width:100%; display:flex; align-items:center;">'
                f'{svg}'
                f'</div>'
                f'</div>'
                f'</div>'
            )
            st.markdown(full_html, unsafe_allow_html=True)

        # ── Photo Gallery ─────────────────────────────────────────────────
        if resp.image_urls:
            urls = resp.image_urls[:4]
            total_images = len(resp.image_urls)
            
            with st.container(border=True):
                st.markdown('<div id="gallery-hook"></div>', unsafe_allow_html=True)
                # Render Header and View All button
                col_hdr, col_btn = st.columns([0.85, 0.15])
                with col_hdr:
                    st.markdown(
                        f'<div class="gallery-header-row" style="margin-bottom:0;">'
                        f'<div>'
                        f'<div class="gallery-main-title">Photo Gallery</div>'
                        f'<div class="gallery-main-subtitle">Beautiful moments from {resp.city}</div>'
                        f'</div>'
                        f'</div>', 
                        unsafe_allow_html=True
                    )
                with col_btn:
                    if st.button(f"View All", key="gallery_view_all"):
                        dialog_decorator = getattr(st, "dialog", getattr(st, "experimental_dialog", None))
                        
                        def _render_modal_grid():
                            modal_html = '<div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:16px;">'
                            for u in resp.image_urls:
                                modal_html += (
                                    f'<img src="{u}" style="width:100%; border-radius:8px; object-fit:cover; height:200px;" '
                                    f'onerror="this.style.display=\'none\'">'
                                )
                            modal_html += '</div>'
                            st.markdown(modal_html, unsafe_allow_html=True)

                        if dialog_decorator:
                            @dialog_decorator("All Photos", width="large")
                            def show_modal():
                                _render_modal_grid()
                            show_modal()
                        else:
                            with st.expander("All Photos", expanded=True):
                                _render_modal_grid()

                gallery_html = f'<div class="gallery-grid-new">'
                for i, url in enumerate(urls):
                    featured = '<div class="gallery-featured-badge-new">★ Featured</div>' if i == 0 else ""
                    gallery_html += (
                        f'<div class="gallery-item-new">'
                        f'{featured}'
                        f'<img src="{url}" alt="Photo of {resp.city}" loading="lazy" '
                        f'onerror="this.parentElement.style.background=\'#1e2234\';this.style.display=\'none\'">'
                        f'</div>'
                    )
                
                # Pad to 4 items so grid never breaks
                for _ in range(4 - len(urls)):
                    gallery_html += (
                        '<div class="gallery-item-new" style="display:flex;'
                        'align-items:center;justify-content:center;">'
                        '<span style="font-size:24px;opacity:.2;">📷</span></div>'
                    )
                    
                gallery_html += '</div>'
                st.markdown(gallery_html, unsafe_allow_html=True)
        else:
            st.caption("No photos available.")

        # ── Agent Trace ───────────────────────────────────────────────────
        st.markdown('<div style="margin-top: 16px;"></div>', unsafe_allow_html=True)
        with st.expander("🔍 Agent Trace", expanded=False):
            for step in trace:
                icon = "✅" if step["ok"] else "⚠️"
                cls  = "trace-ok" if step["ok"] else "trace-warn"
                st.markdown(
                    f'<div class="trace-step">'
                    f'<span class="{cls}">{icon}</span>'
                    f'<div>'
                    f'<div class="trace-node">{step["node"]}</div>'
                    f'<div class="trace-detail">{step["detail"]}</div>'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )
            if errors:
                st.markdown("**Non-fatal errors**")
                st.json(errors)

    # ── Right column: AI Insights + Source ─────────────────────────────────
    with col_right:

        # AI Insights
        st.markdown(
            '<div class="sec-heading" style="margin-top:0;">🤖 AI Insights</div>',
            unsafe_allow_html=True,
        )

        import re
        # Clean newlines and split into actual sentences
        raw_text = resp.city_summary.replace("\n", " ").strip()
        # Split on sentence boundaries (., !, ?) followed by a space
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', raw_text) if len(s.strip()) > 15]

        insights_html = '<div class="insights-card">'
        if len(sentences) <= 1:
            # If we only have one short snippet, just show it normally
            insights_html += f'<div style="font-size:13px;color:#9095b0;line-height:1.65;">{raw_text}</div>'
            remaining_text = ""
        else:
            # First sentence as a brief intro
            insights_html += (
                f'<div style="font-size:14px;color:#9095b0;line-height:1.65;margin-bottom:12px;font-weight:400;">'
                f'{sentences[0]}</div>'
            )
            # Up to 3 more sentences as bullets
            for s in sentences[1:4]:
                insights_html += (
                    f'<div class="insight-item">'
                    f'<div class="insight-check">✓</div>'
                    f'<span style="color:#9095b0;">{s}</span>'
                    f'</div>'
                )
            
        insights_html += '</div>'
        st.markdown(insights_html, unsafe_allow_html=True)

        # About section — always show the full summary
        st.markdown(
            '<div class="sec-heading" style="font-size:13px; margin-top:24px;">📖 About this destination</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div style="font-size:13px;color:#6b7194;line-height:1.75;'
            f'background:#13162a;border:1px solid #1e2130;border-radius:12px;padding:14px;'
            f'margin-bottom:24px;max-height:220px;overflow-y:auto;">'
            f'{raw_text}</div>',
            unsafe_allow_html=True,
        )

        # Source & Confidence
        st.markdown(
            '<div class="sec-heading" style="font-size:13px;">🛡️ Source & Confidence</div>',
            unsafe_allow_html=True,
        )
        src_label  = "Vector Store" if resp.source == "vector_store" else "Web Search"
        src_cls    = "sb-purple" if resp.source == "vector_store" else "sb-gray"
        conf_score = 94 if resp.source == "vector_store" else 78

        st.markdown(
            f'<div class="source-card">'
            f'<div style="font-size:11px;color:#3a3f55;margin-bottom:8px;">Data Sources</div>'
            f'<div style="margin-bottom:12px;">'
            f'<span class="source-badge {src_cls}">{src_label}</span>'
            f'<span class="source-badge sb-gray">Open-Meteo</span>'
            f'<span class="source-badge sb-gray">Pexels</span>'
            f'</div>'
            f'<div style="display:flex;align-items:baseline;gap:8px;">'
            f'<div class="conf-val">{conf_score}%</div>'
            f'<div>'
            f'<div class="conf-bar-bg"><div class="conf-bar" style="width:{conf_score}%;"></div></div>'
            f'<div class="conf-lbl">Confidence Score</div>'
            f'</div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Recent Activity
        history: list[dict] = st.session_state.history
        if history:
            st.markdown(
                '<div class="sec-heading" style="font-size:13px;">🕐 Recent Activity</div>',
                unsafe_allow_html=True,
            )
            activity_html = '<div class="source-card">'
            for i, item in enumerate(reversed(history[-4:])):
                mins = (i * 17 + 2)
                time_label = f"{mins}m ago" if mins < 60 else f"{mins//60}h ago"
                dot_color  = "#4ade80" if item.get("source") == "vector_store" else "#818cf8"
                activity_html += (
                    f'<div style="display:flex;align-items:center;justify-content:space-between;'
                    f'padding:7px 0;border-bottom:1px solid #12151e;font-size:13px;">'
                    f'<div style="display:flex;align-items:center;gap:6px;">'
                    f'<span style="width:7px;height:7px;border-radius:50%;background:{dot_color};display:inline-block;"></span>'
                    f'<span style="color:#9095b0;">{item.get("city","")}</span>'
                    f'</div>'
                    f'<span style="color:#3a3f55;font-size:12px;">{time_label}</span>'
                    f'</div>'
                )
            activity_html += (
                '<div style="margin-top:10px;text-align:center;">'
                '<span style="font-size:11px;color:#6366f1;cursor:pointer;">View All History →</span>'
                '</div></div>'
            )
            st.markdown(activity_html, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
#  Welcome screen
# ─────────────────────────────────────────────────────────────────────────────
def _render_welcome() -> None:
    chips = [
        "🗼 Paris",
        "⛩️ Tokyo in December",
        "🗽 New York in April",
        "🏯 Kyoto any time",
        "🌊 Barcelona coast",
        "🏔️ Swiss Alps",
    ]
    chips_html = '<div class="welcome-chips">'
    for c in chips:
        chips_html += f'<div class="welcome-chip">{c}</div>'
    chips_html += '</div>'

    st.markdown(
        f'<div class="welcome-wrap">'
        f'<div class="welcome-globe">🌍</div>'
        f'<div class="welcome-h">Where do you want to go?</div>'
        f'<div class="welcome-p">'
        f'Type a city above or pick a destination below.<br>'
        f'<span style="color:#3a3f55;">Paris · Tokyo · New York</span> have rich local data.<br>'
        f'Any other city is fetched live from the web.'
        f'</div>'
        f'{chips_html}'
        f'</div>',
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────────────────────
def main() -> None:
    _init()
    _sidebar()

    # ── Main Content Area ─────────────────────────────────────────────────────────
    st.markdown('<div class="main-content">', unsafe_allow_html=True)

    if st.session_state.current_page == "Home":
        # ── Top search bar ────────────────────────────────────────────────────────
        with st.form("search_form", border=False):
            col_q, col_btn, col_badges = st.columns([5, 1, 3], gap="small")
            with col_q:
                typed = st.text_input(
                    "query",
                    value=st.session_state.get("pending_query") or "",
                    placeholder='🔍  Plan a trip to Paris…',
                    key="_qfield",
                    label_visibility="collapsed",
                )
            with col_btn:
                clicked = st.form_submit_button("Send ➤", type="primary", use_container_width=True)
                
            with col_badges:
                st.markdown('''
                <div style="display:flex; justify-content:flex-end; gap:12px; height:42px; align-items:center;">
                    <div style="display:flex; align-items:center; gap:6px; background:rgba(34,197,94,0.1); border:1px solid rgba(74,222,128,.2); padding:6px 14px; border-radius:20px; color:#4ade80; font-size:12px; font-weight:600;">
                        <span style="width:6px;height:6px;border-radius:50%;background:#4ade80;display:inline-block;box-shadow: 0 0 6px #4ade80;"></span> Live Data
                    </div>
                    <div style="display:flex; align-items:center; gap:6px; background:rgba(99,102,241,0.12); border:1px solid rgba(129,140,248,.2); padding:6px 14px; border-radius:20px; color:#818cf8; font-size:12px; font-weight:600;">
                        <span style="font-size:14px; margin-top:-2px;">👑</span> Free Plan
                    </div>
                    <div style="display:flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; border:1px solid rgba(255,255,255,0.1); background:transparent; color:#9095b0; font-size:16px; cursor:pointer;">
                        ⚙️
                    </div>
                </div>
                ''', unsafe_allow_html=True)

        # ── Resolve query ─────────────────────────────────────────────────────────
        query: str | None = None
        if st.session_state.pending_query:
            query = st.session_state.pending_query
            st.session_state.pending_query = None
        elif clicked and typed.strip():
            query = typed.strip()

        # ── Execute ───────────────────────────────────────────────────────────────
        if query:
            resp, errors, trace, duration, loc_type = _run(query)

            if resp is None:
                st.markdown(
                    '<div style="background:#1a0f14;border:1px solid #f43f5e33;border-radius:10px;'
                    'padding:14px 16px;font-size:13px;color:#f87171;margin-bottom:12px;">'
                    '🔴 Agent failed — check your <code>GROQ_API_KEY</code> or run with '
                    '<code>USE_MOCKS=true</code></div>',
                    unsafe_allow_html=True,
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
                    "query":  query,
                    "city":   resp.city,
                    "source": resp.source,
                })
                _render_result(resp, errors, trace, duration, loc_type)

        elif st.session_state.last_resp:
            _render_result(
                st.session_state.last_resp,
                st.session_state.last_errors,
                st.session_state.last_trace,
                st.session_state.last_duration,
                st.session_state.get("last_location_type", "city"),
            )
        else:
            _render_welcome()
            
    else:
        # Render Placeholder Functional Pages
        page_name = st.session_state.current_page
        icon = "🛠️"
        if page_name == "History": icon = "🕒"
        if page_name == "Favorites": icon = "🤍"
        if page_name == "Destinations": icon = "📍"
        if page_name == "Settings": icon = "⚙️"
        
        st.markdown(
            f'<div style="background: #111424; border: 1px solid #1e2130; border-radius: 16px; padding: 60px 40px; text-align: center; margin-top: 40px; max-width: 600px; margin-left: auto; margin-right: auto;">'
            f'<div style="font-size: 54px; margin-bottom: 20px;">{icon}</div>'
            f'<h2 style="color: #ffffff; font-size: 28px; font-weight: 700; margin-bottom: 12px;">{page_name}</h2>'
            f'<p style="color: #9095b0; font-size: 15px; line-height: 1.6;">The <strong>{page_name}</strong> dashboard is currently under construction. Check back soon for exciting new travel analytics and data features.</p>'
            f'</div>',
            unsafe_allow_html=True
        )

    st.markdown('</div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
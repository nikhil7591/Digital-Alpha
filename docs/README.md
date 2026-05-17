# Multi-Modal Travel Assistant — Documentation Index

This folder contains the complete design package for the Multi-Modal Travel Assistant
built with **LangGraph + Streamlit**. Read the docs in the order below.

| # | Document | Purpose |
|---|----------|---------|
| 1 | [01_HLD.md](./01_HLD.md) | High-Level Design — system context, components, data flow, tech-stack decisions |
| 2 | [02_LLD.md](./02_LLD.md) | Low-Level Design — state schema, node contracts, graph wiring, async/memory details |
| 3 | [03_API_SPECS.md](./03_API_SPECS.md) | API specifications for every tool, schema, and structured output |
| 4 | [04_TOOLS_AND_APIS.md](./04_TOOLS_AND_APIS.md) | Concrete list of APIs/SDKs to sign up for, install, and configure |
| 5 | [05_PROJECT_STRUCTURE.md](./05_PROJECT_STRUCTURE.md) | File/folder layout, module responsibilities, starter snippets |
| 6 | [06_BUILD_PLAN.md](./06_BUILD_PLAN.md) | Day-by-day implementation plan with milestones and acceptance criteria |

## TL;DR — what you are building

A Streamlit web app where a user enters a city name. A LangGraph agent decides whether to
pull facts from a **local vector store** (Paris / Tokyo / New York) or fall back to a **live
web search** for unknown cities. It then fans out in **parallel** to fetch a 7-day weather
forecast and an image gallery, packs everything into a **Pydantic-structured response**, and
renders the final page with a summary, a line chart, and an image grid. A LangGraph
**checkpointer** preserves conversational context so follow-up questions like *"what about
next week?"* re-use the cached city summary and only re-fetch weather.

## TL;DR — what APIs you need

| Category | Recommended (free/cheap) | Alternative |
|----------|--------------------------|-------------|
| LLM | **Groq** (`llama-3.1-70b-versatile`) — free, very fast | OpenAI GPT-4o, Anthropic Claude 3.5 Sonnet |
| Embeddings | **HuggingFace `all-MiniLM-L6-v2`** — local, free | OpenAI `text-embedding-3-small` |
| Vector DB | **ChromaDB** (local, embedded) | FAISS, LanceDB |
| Weather | **OpenWeatherMap** (free tier, 1000 calls/day) | Open-Meteo (no key needed) |
| Images | **Unsplash** (free, 50/hr dev tier) | Pexels API, mock URLs |
| Web Search | **Tavily** (free 1000 searches/month) | DuckDuckGo (no key), SerpAPI |

Full setup with env vars and pricing notes in `04_TOOLS_AND_APIS.md`.

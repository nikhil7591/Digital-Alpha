# 04 — Tools & APIs You Need

This is the **shopping list**. Sign up for these accounts, install these packages,
copy these env vars. The whole stack can run on the free tier.

## 1. APIs to sign up for

### 1.1 LLM Provider — pick ONE

| Provider | Why pick it | Sign-up | Env var |
|----------|-------------|---------|---------|
| **Groq (recommended)** | Free, ~10× faster TTFT than OpenAI, OpenAI-compatible API. Runs Llama-3.1-70B / Llama-3.3-70B. | https://console.groq.com → API Keys | `GROQ_API_KEY` |
| OpenAI | Best at structured-output reliability. Costs ~$0.005/query for GPT-4o. | https://platform.openai.com → API keys | `OPENAI_API_KEY` |
| Anthropic | Claude 3.5 Sonnet is excellent at long-form writing. ~$0.003/query. | https://console.anthropic.com → API Keys | `ANTHROPIC_API_KEY` |

**My pick: Groq.** Free, fast, and the assignment doesn't reward you for using a paid
model. Use `llama-3.1-70b-versatile` or the newer `llama-3.3-70b-versatile`.

### 1.2 Weather API — OpenWeatherMap

- Sign up: https://openweathermap.org/api → free account → API keys tab.
- Wait ~10 min for the key to activate (their docs lie about "instant").
- Endpoint used: `/data/2.5/forecast` (5 day / 3 hour resolution — we aggregate to daily).
- Env var: `OPENWEATHER_API_KEY`

**Alternative (no signup):** [Open-Meteo](https://open-meteo.com/) — completely free,
no API key, simpler payload. Code lives in `src/tools/weather_tool.py` behind a feature
flag.

### 1.3 Image API — Unsplash

- Sign up: https://unsplash.com/developers → "Your apps" → "New Application".
- Accept the API guidelines (must credit photographers in production).
- Copy the **Access Key** (not the secret key).
- Env var: `UNSPLASH_ACCESS_KEY`
- Limits: 50 requests/hour on the demo tier; ample for development.

**Alternative:** [Pexels](https://www.pexels.com/api/) (200/hr free), or hard-coded mock
URLs from Unsplash CDN if you want zero signups.

### 1.4 Web Search — Tavily

- Sign up: https://tavily.com → free account → API key.
- Built specifically for agents — returns a synthesized `answer` field on top of links.
- Env var: `TAVILY_API_KEY`
- Limits: 1000 searches/month free.

**Alternative (no key):** `duckduckgo-search` PyPI package — works without signup but
returns only links, not a summary, so you'll need an extra LLM call to condense.

### 1.5 Embeddings — local (no signup)

We use `sentence-transformers/all-MiniLM-L6-v2` running locally via HuggingFace.
~80 MB model, downloaded on first use, runs on CPU in <100 ms per query.

**Alternative:** `OpenAIEmbeddings(model="text-embedding-3-small")` — paid, but higher
quality on edge cases. Set `EMBEDDING_PROVIDER=openai` to switch.

---

## 2. Python packages (`requirements.txt`)

```text
# core
streamlit==1.36.0
python-dotenv==1.0.1
pydantic==2.7.4

# langgraph + langchain
langgraph==0.2.16
langchain==0.2.16
langchain-core==0.2.40

# LLM providers (install only the one you need)
langchain-groq==0.1.9
# langchain-openai==0.1.23
# langchain-anthropic==0.1.23

# vector store
chromadb==0.5.3
sentence-transformers==3.0.1
langchain-huggingface==0.0.3

# tools
httpx==0.27.0                # async HTTP
tavily-python==0.3.3
duckduckgo-search==6.2.0     # no-key fallback

# data + charts
pandas==2.2.2
plotly==5.22.0

# dev
pytest==8.2.2
respx==0.21.1
ruff==0.5.0
```

Install with:
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 3. System-level dependencies

- **Python 3.11+** (LangGraph >=0.2 requires it).
- **~500 MB disk** for the HuggingFace model cache + ChromaDB.
- **Internet** at install time and at runtime for live APIs (mocks work offline).

## 4. `.env.example`

```dotenv
# ---- LLM ----
LLM_PROVIDER=groq                           # groq | openai | anthropic
LLM_MODEL=llama-3.1-70b-versatile
GROQ_API_KEY=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=

# ---- Tools ----
OPENWEATHER_API_KEY=
UNSPLASH_ACCESS_KEY=
TAVILY_API_KEY=

# ---- App ----
USE_MOCKS=false                             # true to bypass all external APIs
EMBEDDING_PROVIDER=huggingface              # huggingface | openai
VECTOR_DIR=./data/chroma
LOG_LEVEL=INFO
APP_PORT=8501
```

Copy to `.env` and fill in. **Never commit `.env`** — it should be in `.gitignore`.

## 5. Decision matrix: live vs mock for the demo

| Scenario | Recommended |
|----------|-------------|
| Submitting to evaluators who may not have keys | **Mocks ON** by default + `.env.example` for live |
| Local development | Live for whatever you have keys for, mocks for the rest |
| Grading-day demo on flaky wifi | Mocks ON for weather + images, live LLM |

The toggle is a single env var: `USE_MOCKS=true`. The code path is the same — only the
implementation behind `get_weather` / `get_images` / `web_search` differs.

## 6. Optional plus-ones (not required)

| Tool | When to add |
|------|-------------|
| **LangSmith** | If you want a trace UI for the graph. `LANGCHAIN_TRACING_V2=true` + key. |
| **Redis** | Replace `MemorySaver` with `RedisSaver` for cross-restart memory. |
| **Docker** | One-command demo: `docker compose up`. |
| **Sentry** | Production error tracking. |

## 7. Quick-start commands

```bash
# 1. clone + venv
git clone <repo> && cd travel-assistant
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. configure
cp .env.example .env
# edit .env, paste your Groq key

# 3. seed the vector store (idempotent)
python -m src.vectorstore.seed_data

# 4. run
streamlit run app.py
# open http://localhost:8501
```

## 8. What you do NOT need

- A GPU. Embeddings run fine on CPU; LLM is remote.
- A database server. ChromaDB is embedded.
- A cloud account. Everything runs on your laptop.
- Docker. Nice-to-have, not required.
- Node.js. The frontend is Streamlit.

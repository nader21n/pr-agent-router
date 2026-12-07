# Cost-Aware Agent Router

A small local app that routes each task to a cheap or frontier model, runs one agent loop whose only tool is a local RAG index (KnowledgeHub), streams the run live over SSE, and shows the estimated cost per completed task — computed from a published price table, never real spending.

**Why it exists:** agent cost is dominated by re-reading cached context every step, yet most people compare models by headline token price. This project makes the real number visible and tests whether a simple router can keep quality while cutting estimated cost.

## Architecture

```
task
  → rules router (src/router.py)
      → cheap model  (openai/gpt-oss-20b)
      → frontier model (openai/gpt-oss-120b)
  → tool: KnowledgeHub HTTP service (:8000, src/kh_server.py in the KH project)
  → AG-UI-style events over SSE (:8001)
  → dashboard (src/dashboard.html)
  → cost ledger (data/ledger.jsonl)
```

## Setup

Prerequisites: Python 3.14, the KnowledgeHub project next door (`E:\AiEngineer\pr-knowledge-hub`), a Groq API key (free tier).

1. Create the venv and install pinned packages (versions verified on Python 3.14):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install fastapi==0.133.1 uvicorn==0.54.0 pydantic==2.14.1 groq==1.7.0
```

2. In the KnowledgeHub venv, install the web stack for its server:

```powershell
python -m pip install fastapi==0.133.1 uvicorn==0.54.0 httpx==0.29.0
```

3. Put your Groq API key in `.env` (the variable whose name ends with `API_KEY`). Never commit it — `.gitignore` already covers it.
4. Fill `prices.json` from the official pricing page linked in its `source_url` field, and set `checked_on` to the date you checked. No price is ever guessed.
5. Terminal 1 (KnowledgeHub root, its venv active): `python -m src.kh_server` — serves on port 8000, loads the Chroma index once at startup (lifespan).
6. Terminal 2 (this project): `python src/agent_app.py` — serves on port 8001.
7. Open `http://127.0.0.1:8001/`, type a task, click **Run**.

## How cost is computed

Every LLM call's `usage` object is priced from `prices.json` (USD per 1M tokens):

```
fresh  = max(prompt_tokens - cached_tokens, 0)
cost   = fresh*input_price + cached_tokens*cached_price + completion_tokens*output_price   (per 1M)
```

- `cached_tokens` lives at `usage.prompt_tokens_details.cached_tokens` and is often absent: when it is missing/null we record `cached_tokens = 0` and `cache_field_missing = true`. We never guess a cache number.
- If a model has no published cached-token price, the input price is used and the assumption is recorded in the row.
- Every dashboard number is labelled **estimated** — it is a reproducible estimate from a published table, not a bill.

Each call (LLM or tool) is appended as one JSON line in `data/ledger.jsonl` with tokens, cost, latency, and status (including failures).

## The router

Deterministic keyword rules (`src/router.py`): comparison/synthesis signals (`compare`, `contrast`, `synthesize`, `across all`, ...) route to the frontier model; very long tasks escalate; everything else defaults to cheap. Every decision returns a human-readable reason. Rules first, deliberately: no training data, no GPU needed (this machine has 4GB VRAM), fully transparent and testable.

## Evaluation (Step 7)

20 tasks (`data/labeled_tasks.csv`, 10 cheap-labeled + 10 frontier-labeled). Each task is retrieved once, then answered three ways: always-cheap, always-frontier, and router. Answers are scored 0/1/2 by a human judge. Reproduce with:

```powershell
python src/eval_run.py
```

Measured results (estimates from `prices.json`):

| Route | Avg quality (0–2) | Est. cost (20 tasks) | ms/call |
|---|---|---|---|
| always-cheap | 1.85 | $0.003559 | 624 |
| always-frontier | 1.25 | $0.007636 | 1067 |
| **router** | **1.90** | $0.006517 | 983 |

Router metrics: confusion TP=10 FP=0 FN=0 TN=10; regret 0/10 (no cheap-routed answer scored below 2); saves 15% vs always-frontier.

Honest caveats:

- The labels were written with the same rule the router uses, so the 100% confusion accuracy is circular. The meaningful router evidence is the regret and the quality/cost trade-off above.
- Always-frontier scored *lowest* on quality despite the highest cost: on several simple factoids it refused to answer when the exact passage was not in the top-2 retrieved chunks ("the context does not contain..."), while the cheap model answered correctly. This is an end-to-end (retrieval + model) result, not a verdict on the model alone.
- Prompt caching was observed once in 60 calls (256 cached tokens): with a different context per task, cache hits are naturally rare.

## Project layout

```
src/router.py        rules router: task -> tier + reason
src/tool_client.py   HTTP client for KnowledgeHub (timeout + latency)
src/ledger.py        cost computation + JSONL ledger
src/agent_app.py     demo run as AG-UI events over SSE (:8001)
src/dashboard.html   live dashboard page
src/eval_run.py      baselines + router evaluation
data/labeled_tasks.csv
data/ledger.jsonl        (gitignored runtime data)
data/eval_results.jsonl  (gitignored runtime data)
prices.json              published price table (filled by hand, dated)
```

KnowledgeHub side: `src/kh_server.py` in the KnowledgeHub project exposes `GET /health` and `POST /search` over its existing Chroma index.

## Limitations and next steps

- The specialized decision model is deliberately deferred: 4GB VRAM cannot train it comfortably, and rules give a transparent baseline first. A tiny LoRA or a hosted classifier is a later phase.
- The LLM-as-router variant (one cheap model call to classify) is the natural next comparison.
- Out of scope for v1: auth, multi-user, deployment. Costs are estimates, not invoices.

## Key decisions

- **HTTP + FastAPI** between the agent and KnowledgeHub (chosen to learn FastAPI properly — it is the standard for AI backends): typed contracts, automatic docs, clear status codes (422 validation, 503 not-ready), lifespan loading, and TestClient tests.
- **Retrieval-only tool**: the tool returns chunks; the agent's model does the answering. No double LLM spend.
- **Free-only**: Groq free tier + a published price table. No card, no billing API.

# Cost-Aware Agent Router

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.133.1-009688?logo=fastapi&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-free%20tier-F55036)
![License](https://img.shields.io/badge/License-MIT-green)

A small local app that routes each task to a cheap or frontier model, runs a fixed demo pipeline (route -> retrieve -> answer) whose retrieval step calls a local RAG index (KnowledgeHub), streams the run live over SSE, and shows the estimated cost per completed task — computed from a published price table, never real spending.

**Why it exists.** Agent cost is dominated by re-reading cached context on every step, yet most people compare models by headline token price. This project makes the real number visible, and tests whether a simple router can keep quality while cutting estimated cost.

## Demo

Live SSE event stream captured from a real run (the dashboard renders the same stream in the browser):

![Live dashboard](docs/dashboard.png)

![Live SSE event stream from a real run](docs/demo-events.png)

## Architecture

![System architecture](docs/architecture.svg)

Request flow, in order:

1. The task enters the **rules router**, which picks a tier (`cheap` / `frontier`) and returns a human-readable reason.
2. The **tool client** calls the KnowledgeHub HTTP service (`POST /search`) and measures latency.
3. The selected model answers from the retrieved context; tokens are priced from `prices.json` and every call is appended to the cost ledger.
4. Every step is streamed to the dashboard as an AG-UI-style event over SSE, ending with a `COST_UPDATE`.

> **Not an autonomous loop (yet).** `demo_run` follows a fixed sequence written in Python; the model only writes the final answer and never decides whether to call the tool. A model-driven tool-calling loop is the planned next step (the DocuAgent project).

## Features

- ✅ Transparent **rules router** — every decision carries its reason, zero API cost to decide
- ✅ KnowledgeHub exposed as a small **FastAPI service** (`/health`, `/search`) with typed contracts
- ✅ **Cost ledger** (JSONL) recording tokens, estimated cost, latency, and status — including failures
- ✅ Live **SSE dashboard** with event log, tier, tool latency, and estimated cost cards
- ✅ Honest handling of the prompt-cache field: when the API returns `null`, we record `0` and flag `cache_field_missing` instead of guessing
- ✅ Measured evaluation: 3 routes × 20 tasks with a human 0–2 quality rubric
- ✅ **Free-only** end to end: Groq free tier + a published price table. No card, no billing API

## Quickstart

Prerequisites: Python 3.14, the KnowledgeHub project next door (`E:\AiEngineer\pr-knowledge-hub`), a Groq API key (free tier).

**1. This project — venv and pinned packages** (versions verified on Python 3.14):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install fastapi==0.133.1 uvicorn==0.54.0 pydantic==2.14.1 groq==1.7.0
```

**2. KnowledgeHub venv — install the web stack for its server:**

```powershell
python -m pip install fastapi==0.133.1 uvicorn==0.54.0 httpx==0.29.0
```

**3. Secrets and prices**

- Put your Groq API key in `.env` (the variable whose name ends with `API_KEY`). Never commit it — `.gitignore` already covers it.
- Fill `prices.json` from the official pricing page linked in its `source_url` field, and set `checked_on` to the date you checked. No price is ever guessed.

**4. Run it (two terminals)**

Terminal 1 — KnowledgeHub (its venv active, from its root):

```powershell
python -m src.kh_server
```

Terminal 2 — this project:

```powershell
python src/agent_app.py
```

**5.** Open `http://127.0.0.1:8001/`, type a task, click **Run**.

## How cost is computed

Every LLM call's `usage` object is priced from `prices.json` (USD per 1M tokens):

```
fresh  = max(prompt_tokens - cached_tokens, 0)
cost   = fresh*input_price + cached_tokens*cached_price + completion_tokens*output_price   (per 1M)
```

Published prices used (checked 2026-12-07):

| Model | Input | Cached input | Output |
|---|---:|---:|---:|
| `openai/gpt-oss-20b` (cheap) | $0.17 | $0.09 | $0.36 |
| `openai/gpt-oss-120b` (frontier) | $0.33 | $0.17 | $0.71 |

- `cached_tokens` lives at `usage.prompt_tokens_details.cached_tokens` and is often absent: when it is missing/null we record `cached_tokens = 0` and `cache_field_missing = true`. We never guess a cache number.
- If a model has no published cached-token price, the input price is used and the assumption is recorded in the row.
- Every dashboard number is labelled **estimated** — a reproducible estimate from a published table, not a bill.

Each call (LLM or tool) is appended as one JSON line in `data/ledger.jsonl` with tokens, cost, latency, and status (including failures).

## The router

Deterministic keyword rules (`src/router.py`):

| Signal family | Examples | Route |
|---|---|---|
| Comparison | `compare`, `contrast`, `versus`, `difference` | frontier |
| Synthesis | `synthesize`, `across all` | frontier |
| Judgement | `which is better`, `trade-off` | frontier |
| Very long task (>60 words) | — | frontier |
| Everything else | — | cheap (default) |

Rules first, deliberately: no training data, no GPU needed (this machine has 4GB VRAM), fully transparent and testable. The default is cheap because the frontier model costs more — escalate only with evidence.

## Evaluation

20 tasks (`data/labeled_tasks.csv`, 10 cheap-labeled + 10 frontier-labeled). Each task is retrieved once, then answered three ways: always-cheap, always-frontier, and router. Answers are scored 0/1/2 by a human judge. Reproduce with:

```powershell
python src/eval_run.py
```

Measured results (estimates from `prices.json`):

| Route | Avg quality (0–2) | Est. cost (20 tasks) | ms/call |
|---|---:|---:|---:|
| always-cheap | 1.85 | $0.003559 | 624 |
| always-frontier | 1.25 | $0.007636 | 1067 |
| **router** | **1.90** | $0.006517 | 983 |

Router metrics: confusion TP=10 FP=0 FN=0 TN=10; regret 0/10 (no cheap-routed answer scored below 2); saves 15% vs always-frontier. Honest read: always-cheap was almost as good (1.85 vs 1.90) at the lowest cost, so on 20 tasks the router's benefit is not proven — its value here is transparency and regret control, not a proven saving.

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
src/kh_server.py     (in the KnowledgeHub project) FastAPI retrieval service (:8000)
docs/architecture.svg
docs/demo-events.png
data/labeled_tasks.csv
data/ledger.jsonl        (gitignored runtime data)
data/eval_results.jsonl  (gitignored runtime data)
prices.json              published price table (filled by hand, dated)
```

KnowledgeHub side: `src/kh_server.py` in the [KnowledgeHub project](https://github.com/nader21n/pr-knowledge-hub) exposes `GET /health` and `POST /search` over its existing Chroma index — see that repo for the service itself.

## Design decisions

- **HTTP + FastAPI** between the agent and KnowledgeHub (chosen to learn FastAPI properly — it is the standard for AI backends): typed contracts, automatic docs, clear status codes (422 validation, 503 not-ready), lifespan loading (index loaded once at startup), and TestClient tests.
- **Retrieval-only tool**: the tool returns chunks; the agent's model does the answering. No double LLM spend.
- **Free-only**: Groq free tier + a published price table. No card, no billing API.
- **Reasoning budget discipline**: the cheap tier runs with `reasoning_effort="low"` — on this model family most completion tokens are hidden reasoning, and an explicit budget keeps answers non-empty and costs predictable.

## Limitations and next steps

- The specialized decision model is deliberately deferred: 4GB VRAM cannot train it comfortably, and rules give a transparent baseline first. A tiny LoRA or a hosted classifier is a later phase.
- The LLM-as-router variant (one cheap model call to classify) is the natural next comparison.
- Out of scope for v1: auth, multi-user, deployment. Costs are estimates, not invoices.

## License

MIT — see [LICENSE](LICENSE).

# HANDOFF — Cost-Aware Agent Router

Status: Step 1 (setup) almost done. Next chat: read this file, then ask ONE question, then continue at Step 2.

## Goal
A small local app that routes a task to a cheap or frontier model, runs one agent loop whose only tool is KnowledgeHub, streams the run over AG-UI/SSE, and shows estimated cost computed from a published price table (never real spending).

## Rules (do not break)
- The user types and runs every command. Give exact file + code + command, one action at a time.
- One step -> one Check -> ONE plain-text question -> stop and wait. No timed picker.
- If the user says "مش فاهم": do NOT resend the same doc. Tutorial rewrite: mental model, small examples, numbered execution order, line by line, errors.
- Language: Egyptian Arabic, simple and friendly. Technical terms stay in English (API, token, cache, router, tool, venv...).
- Free-only. API key lives in .env (GROQ_API_KEY), never committed, never shared in chat.

## Verified facts
- Provider: Groq. SDK `groq` 1.7.0.
- SDK declares: usage.prompt_tokens, usage.completion_tokens, usage.total_tokens, optional usage.prompt_tokens_details.cached_tokens, optional usage.completion_tokens_details.reasoning_tokens, timing fields (prompt_time, completion_time, queue_time, total_time), and x_groq.usage dram/sram cached tokens.
- LIVE PROBE RESULT (ran successfully): model `openai/gpt-oss-20b`; `prompt_tokens_details` came back **null** (no cached_tokens on that call); `reasoning_tokens` = 18 of 20 completion tokens; timing fields present.
  => Cost code MUST treat missing/null cached tokens as 0 and flag `cache_field_missing=true`. Never guess.
- No prices are hard-coded. `prices.json` was filled by the user from https://console.groq.com/docs/pricing with a checked_on date.

## Current state (Step 1)
- Folder: E:\AiEngineer\pr-agent-router
- venv: folder `venv` (Python 3.14.6), activated. NOTE: folder is `venv`, NOT `.venv`.
- Packages installed: fastapi==0.133.1, uvicorn==0.54.0, pydantic==2.14.1, groq==1.7.0
- `.env` contains GROQ_API_KEY (do not print it, do not commit it).
- `.gitignore` written: venv/, __pycache__/, *.pyc, .env, data/*.json, .pytest_cache/
- `prices.json` filled by user from the official pricing page.
- `probe_usage.py` created and RUN: printed USAGE FIELDS and wrote `data/usage_probe.json`. Check passed.
- Git repo initialized. `.env` correctly ignored.
- STILL PENDING: copy THIS handoff into the project folder; commit .gitignore (may still show M), prices.json, probe_usage.py, HANDOFF.md. Suggested message: "chore: setup, price table, usage probe". `.vscode/` untracked is fine to leave.

## Next steps
1. Copy this file to E:\AiEngineer\pr-agent-router\HANDOFF.md (scratch is pruned after 24h idle — do it now).
2. Commit: git add .gitignore prices.json probe_usage.py HANDOFF.md ; git commit -m "chore: setup, price table, usage probe". Verify with git status --short (only .vscode/ may remain).
3. Step 2: simple rules router + seed labeled tasks (20). Then Step 3: KnowledgeHub as tool.

## Skills (verified installed 2026-11-28)
Load when relevant: ag-ui-protocol, llm-agent-cost-optimization, pdf, plan, ai-project-delivery.
Deferred (installed, NOT v1): decision-models, bm25-semantic-rerank-rag, token-pooling-retrieval.

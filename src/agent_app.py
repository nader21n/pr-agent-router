# src/agent_app.py - demo run as AG-UI events over SSE (Step 5)
import json
import time
import uuid
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from groq import Groq
from router import route
from tool_client import knowledge_search
from ledger import append_record, compute_cost, load_prices

CHEAP_MODEL = "openai/gpt-oss-20b"
FRONTIER_MODEL = "openai/gpt-oss-120b"
app = FastAPI(title="Agent Router demo (AG-UI over SSE)")


def _groq_client():
    env = {}
    for line in Path(".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return Groq(api_key=env["GROQ_API_KEY"])


def sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


def demo_run(task: str, top_k: int = 3):
    run_id = uuid.uuid4().hex[:8]
    yield sse({"type": "RUN_STARTED", "runId": run_id, "task": task})
    time.sleep(0.4)
    yield sse({"type": "STEP_STARTED", "runId": run_id, "stepName": "route"})
    d = route(task)
    yield sse(
        {
            "type": "STEP_FINISHED",
            "runId": run_id,
            "stepName": "route",
            "tier": d["tier"],
            "reason": d["reason"],
        }
    )
    time.sleep(0.4)
    yield sse({"type": "STEP_STARTED", "runId": run_id, "stepName": "knowledge_search"})
    yield sse(
        {
            "type": "TOOL_CALL_START",
            "runId": run_id,
            "toolCallId": "tc1",
            "toolCallName": "knowledge_search",
        }
    )
    try:
        found = knowledge_search(task, top_k=top_k)
    except RuntimeError as e:
        yield sse({"type": "RUN_ERROR", "runId": run_id, "message": str(e)})
        return

    sources = [f"{c['source']} p{c['page']}" for c in found["chunks"]]
    yield sse(
        {
            "type": "TOOL_CALL_RESULT",
            "runId": run_id,
            "toolCallId": "tc1",
            "content": {
                "count": found["count"],
                "sources": sources,
                "latency_ms": found["latency_ms"],
            },
        }
    )
    yield sse(
        {"type": "STEP_FINISHED", "runId": run_id, "stepName": "knowledge_search"}
    )
    time.sleep(0.4)

    yield sse({"type": "STEP_STARTED", "runId": run_id, "stepName": "answer"})
    context = "\n\n".join(c["text"] for c in found["chunks"][:2])
    model = CHEAP_MODEL if d["tier"] == "cheap" else FRONTIER_MODEL
    kwargs = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": f"Answer in 2-3 sentences using only this context:\n{context}\n\nQuestion: {task}",
            }
        ],
        "max_completion_tokens": 1000,
    }
    if model == CHEAP_MODEL:
        kwargs["reasoning_effort"] = "low"
    resp = _groq_client().chat.completions.create(**kwargs)

    answer_text = resp.choices[0].message.content or ""
    yield sse(
        {
            "type": "TEXT_MESSAGE_CONTENT",
            "runId": run_id,
            "messageId": "m1",
            "delta": answer_text,
        }
    )
    yield sse({"type": "STEP_FINISHED", "runId": run_id, "stepName": "answer"})
    cost = compute_cost(model, resp.usage.model_dump(), load_prices())
    append_record(
        {"kind": "llm", "status": "ok", "tier": d["tier"], "run_id": run_id, **cost}
    )
    yield sse({"type": "COST_UPDATE", "runId": run_id, **cost})
    yield sse({"type": "RUN_FINISHED", "runId": run_id})


@app.get("/")
def dashboard():
    return FileResponse(Path(__file__).with_name("dashboard.html"))


@app.get("/events")
def events(task: str = "how do transformers use attention?", top_k: int = 3):
    return StreamingResponse(
        demo_run(task, top_k),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8001)

# src/eval_run.py - Step 7: 3 routes x 20 tasks, user-judged quality (0-2)
import csv
import time
from pathlib import Path

from groq import Groq

from ledger import append_record, compute_cost, load_prices
from router import route
from tool_client import knowledge_search

CHEAP_MODEL = "openai/gpt-oss-20b"
FRONTIER_PREFS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "qwen/qwen3-32b"]
RESULTS = Path("data/eval_results.jsonl")


def _client():
    env = {}
    for line in Path(".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    for k, v in env.items():
        if k.endswith("API_KEY"):
            return Groq(api_key=v)
    raise SystemExit("API key not found in .env")


def pick_frontier(available):
    for name in FRONTIER_PREFS:
        if name in available:
            return name
    print("No frontier candidate found. Chat-like models available:")
    print([m for m in available if "whisper" not in m and "guard" not in m])
    raise SystemExit("Tell the assistant the frontier model name to use.")


def ask_answer(client, model, question, context, effort):
    kwargs = {
        "model": model,
        "max_completion_tokens": 1000,
        "messages": [
            {
                "role": "user",
                "content": f"Answer using only this context:\n{context}\n\nQuestion: {question}",
            }
        ],
    }
    if effort:
        kwargs["reasoning_effort"] = effort

    t0 = time.perf_counter()
    resp = client.chat.completions.create(**kwargs)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    return resp.choices[0].message.content or "", resp.usage.model_dump(), ms


def judge(route_name, task_id, answer):
    print(f"\n--- {route_name} | {task_id} answer ---\n{answer[:500]}")
    while True:
        s = input("Score 0=wrong 1=partial 2=good (or q to quit): ").strip()
        if s in ("0", "1", "2"):
            return int(s)
        if s == "q":
            raise SystemExit("Stopped by user. Rows so far are saved.")


def main():
    client = _client()
    available = [m.id for m in client.models.list().data]
    frontier = pick_frontier(available)
    prices = load_prices()
    for name in (CHEAP_MODEL, frontier):
        p = prices["models"].get(name) or {}
        if p.get("input_per_1m") is None:
            print(
                f"PRICE MISSING for {name}. Fill prices.json from the official page, then rerun."
            )
            return

    print("CHEAP:", CHEAP_MODEL, "| FRONTIER:", frontier)
    tasks = list(csv.DictReader(open("data/labeled_tasks.csv", encoding="utf-8")))
    RESULTS.parent.mkdir(exist_ok=True)
    stats = {}
    for row in tasks:
        found = knowledge_search(row["text"], top_k=3)
        context = "\n\n".join(c["text"] for c in found["chunks"][:2])
        decision = route(row["text"])
        runs = [
            ("always-cheap", CHEAP_MODEL, decision),
            ("always-frontier", frontier, None),
            (
                "router",
                CHEAP_MODEL if decision["tier"] == "cheap" else frontier,
                decision,
            ),
        ]
        for route_name, model, dec in runs:
            effort = "low" if model == CHEAP_MODEL else None
            text, usage, ms = ask_answer(client, model, row["text"], context, effort)
            cost = compute_cost(model, usage, prices)
            score = judge(route_name, row["task_id"], text)
            rec = {
                "task_id": row["task_id"],
                "label": row["label"],
                "route": route_name,
                "model": model,
                "tier": dec["tier"] if dec else None,
                "score": score,
                "latency_ms": ms,
                **cost,
            }
            append_record(rec, path=RESULTS)
            stats.setdefault(route_name, []).append(rec)

    print_summary(stats)


def print_summary(stats):
    print("\n=== SUMMARY ===")
    print(f"{'route':18s} {'avgQ':>5s} {'est.cost':>10s} {'ms/call':>8s}")
    totals = {}
    for name, rows in stats.items():
        avg_q = sum(r["score"] for r in rows) / len(rows)
        tot = sum(r["cost_usd"] for r in rows)
        avg_ms = sum(r["latency_ms"] for r in rows) / len(rows)
        totals[name] = tot
        print(f"{name:18s} {avg_q:5.2f} ${tot:10.6f} {avg_ms:8.0f}")

    rr = stats.get("router", [])
    tp = sum(1 for r in rr if r["tier"] == "frontier" and r["label"] == "frontier")
    fp = sum(1 for r in rr if r["tier"] == "frontier" and r["label"] == "cheap")
    fn = sum(1 for r in rr if r["tier"] == "cheap" and r["label"] == "frontier")
    tn = sum(1 for r in rr if r["tier"] == "cheap" and r["label"] == "cheap")
    cheap_rows = [r for r in rr if r["tier"] == "cheap"]
    regret = [r for r in cheap_rows if r["score"] < 2]
    print(
        f"confusion TP={tp} FP={fp} FN={fn} TN={tn} | router-cheap regret {len(regret)}/{len(cheap_rows)}"
    )
    if (
        "always-frontier" in totals
        and "router" in totals
        and totals["always-frontier"] > 0
    ):
        saving = (
            (totals["always-frontier"] - totals["router"])
            / totals["always-frontier"]
            * 100
        )
        print(f"router saves {saving:.0f}% vs always-frontier")


if __name__ == "__main__":
    main()

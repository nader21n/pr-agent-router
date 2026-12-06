# src/ledger.py - cost ledger: every call becomes one JSON line (Step 4)
import json
from datetime import datetime, timezone
from pathlib import Path

PRICES_PATH = Path("prices.json")
LEDGER_PATH = Path("data/ledger.jsonl")


def load_prices(path=PRICES_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _cached_tokens(usage):
    details = usage.get("prompt_tokens_details") or {}
    cached = details.get("cached_tokens")
    if cached is None:
        return 0, True
    return int(cached), False


def compute_cost(model, usage, prices):
    p = prices["models"].get(model)
    if p is None or p.get("input_per_1m") is None:
        raise ValueError(f"No filled price for model: {model} (see prices.json)")
    prompt = int(usage["prompt_tokens"])
    completion = int(usage["completion_tokens"])
    cached, missing = _cached_tokens(usage)
    cached_price = p.get("cached_input_per_1m")
    assumption = None
    if cached_price is None:
        cached_price = p["input_per_1m"]
        assumption = "cached price = input price (no published cached price)"
    fresh = max(prompt - cached, 0)
    cost = (
        fresh * p["input_per_1m"]
        + cached * cached_price
        + completion * p["output_per_1m"]
    ) / 1_000_000
    reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    out = {
        "model": model,
        "prompt_tokens": prompt,
        "cached_tokens": cached,
        "cache_field_missing": missing,
        "completion_tokens": completion,
        "reasoning_tokens": reasoning,
        "assumption": assumption,
    }
    out["cost_usd"] = round(cost, 6)
    return out


def append_record(record, path=LEDGER_PATH):
    record = {"ts": datetime.now(timezone.utc).isoformat(), **record}
    Path(path).parent.mkdir(exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return record


if __name__ == "__main__":
    probe = json.loads(Path("data/usage_probe.json").read_text(encoding="utf-8"))
    rec = compute_cost(probe["model"], probe["usage"], load_prices())
    print(json.dumps(rec, indent=2))
    append_record({"kind": "llm", "status": "ok", **rec})
    print("CHECK: row appended to data/ledger.jsonl")

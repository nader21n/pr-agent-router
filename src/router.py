# src/router.py - rules router v1: task -> tier + reason
SIGNALS = [
    "compare",
    "contrast",
    "difference",
    "versus",
    "synthesize",
    "across all",
    "which is better",
    "trade-off",
]


def route(task: str) -> dict:
    text = task.lower()
    hits = [s for s in SIGNALS if s in text]
    if hits:
        return {"tier": "frontier", "reason": "hard signal: " + hits[0]}
    if len(task.split()) > 60:
        return {"tier": "frontier", "reason": "very long task"}
    return {"tier": "cheap", "reason": "no hard signal (default cheap)"}


if __name__ == "__main__":
    import csv

    rows = list(csv.DictReader(open("data/labeled_tasks.csv", encoding="utf-8")))
    correct = 0
    for r in rows:
        got = route(r["text"])
        ok = got["tier"] == r["label"]
        correct += ok
        print(
            r["task_id"],
            "label:",
            r["label"],
            "| got:",
            got["tier"],
            "|",
            got["reason"],
            "|",
            "OK" if ok else "X",
        )
    print(f"ACCURACY: {correct}/{len(rows)} = {correct / len(rows):.0%}")

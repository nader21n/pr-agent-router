import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledger import compute_cost
from router import route

PRICES = {"models": {"m": {"input_per_1m": 1.0, "cached_input_per_1m": 0.5, "output_per_1m": 2.0}}}


def test_compute_cost_known_numbers():
    usage = {"prompt_tokens": 1000, "completion_tokens": 500,
             "prompt_tokens_details": {"cached_tokens": 200}}
    out = compute_cost("m", usage, PRICES)
    assert out["cached_tokens"] == 200
    assert out["cache_field_missing"] is False
    assert out["cost_usd"] == 0.0019


def test_compute_cost_null_cached():
    usage = {"prompt_tokens": 1000, "completion_tokens": 500,
             "prompt_tokens_details": None}
    out = compute_cost("m", usage, PRICES)
    assert out["cached_tokens"] == 0
    assert out["cache_field_missing"] is True
    assert out["cost_usd"] == 0.002


def test_router_frontier_signals():
    for text in ["compare these two papers", "contrast the two methods",
                 "explain the difference between them", "BERT versus GPT",
                 "synthesize the findings", "across all documents",
                 "which is better for classification", "discuss the trade-off"]:
        assert route(text)["tier"] == "frontier", text


def test_router_default_cheap():
    assert route("What year was BERT published?")["tier"] == "cheap"


def test_router_long_task():
    assert route(" ".join(["word"] * 61))["tier"] == "frontier"

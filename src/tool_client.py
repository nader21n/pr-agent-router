import time
import httpx

try:
    from src.ledger import append_record
except ImportError:
    from ledger import append_record

BASE_URL = "http://127.0.0.1:8000"


def knowledge_search(query: str, top_k: int = 5, timeout: float = 30.0) -> dict:
    start = time.perf_counter()
    try:
        r = httpx.post(
            f"{BASE_URL}/search", json={"query": query, "top_k": top_k}, timeout=timeout
        )
        r.raise_for_status()
    except httpx.HTTPStatusError as e:
        ms = round((time.perf_counter() - start) * 1000, 1)
        append_record(
            {
                "kind": "tool",
                "tool": "knowledge_search",
                "query": query,
                "status": "error",
                "http_status": e.response.status_code,
                "latency_ms": ms,
            }
        )
        raise RuntimeError(f"KnowledgeHub HTTP {e.response.status_code}") from e

    except httpx.TimeoutException as e:
        ms = round((time.perf_counter() - start) * 1000, 1)
        append_record(
            {
                "kind": "tool",
                "tool": "knowledge_search",
                "query": query,
                "status": "error",
                "error": "timeout",
                "latency_ms": ms,
            }
        )
        raise RuntimeError("KnowledgeHub timed out") from e
    except httpx.ConnectError as e:
        ms = round((time.perf_counter() - start) * 1000, 1)
        append_record(
            {
                "kind": "tool",
                "tool": "knowledge_search",
                "query": query,
                "status": "error",
                "error": "unreachable",
                "latency_ms": ms,
            }
        )
        raise RuntimeError("KnowledgeHub unreachable - is kh_server running?") from e

    latency_ms = round((time.perf_counter() - start) * 1000, 1)
    data = r.json()
    append_record(
        {
            "kind": "tool",
            "tool": "knowledge_search",
            "query": query,
            "top_k": top_k,
            "count": data["count"],
            "status": "ok",
            "latency_ms": latency_ms,
        }
    )
    return {"chunks": data["chunks"], "count": data["count"], "latency_ms": latency_ms}


if __name__ == "__main__":
    out = knowledge_search("how do transformer models use attention?", top_k=3)
    print("count:", out["count"], "| latency_ms:", out["latency_ms"])
    for c in out["chunks"]:
        print(
            "-",
            c["source"],
            "p" + str(c["page"]),
            "|",
            c["text"][:80].replace("\n", " "),
        )

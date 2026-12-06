import time
import httpx

BASE_URL = "http://127.0.0.1:8000"


def knowledge_search(query: str, top_k: int = 5, timeout: float = 30.0) -> dict:
    start = time.perf_counter()
    try:
        r = httpx.post(
            f"{BASE_URL}/search", json={"query": query, "top_k": top_k}, timeout=timeout
        )
        r.raise_for_status()

    except httpx.TimeoutException as e:
        raise RuntimeError("KnowledgeHub timed out") from e
    except httpx.ConnectError as e:
        raise RuntimeError("KnowledgeHub unreachable - is kh_server running?") from e
    latency_ms = (time.perf_counter() - start) * 1000
    data = r.json()
    return {
        "chunks": data["chunks"],
        "count": data["count"],
        "latency_ms": round(latency_ms, 1),
    }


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

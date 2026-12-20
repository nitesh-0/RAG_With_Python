"""
Day 5: FastAPI service — Learning copy (read-only).

Longer explanations + TestClient latency breakdown. The runnable server is Working/day5/api.py.
Run from the Working folder:
    uv run python ../Learning/day5/api.py

What this demonstrates:
    1. Reusing Day 2, 3, and 4 modules without rewriting RAG logic.
    2. Loading MiniLM and the index once in `lifespan` into `app.state`.
    3. Splitting `/ask` timing into embed_ms, search_ms, and llm_ms to see
       where latency actually goes.
"""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
WORKING_DIR = ROOT_DIR / "Working"
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day5.api import app  # noqa: E402


def run_latency_check():
    """Call /health and /ask through TestClient (triggers lifespan startup)."""
    queries = [
        "How do I undo my most recent database migration in Alembic?",
        "How do I keep Postgres data when a Docker container is deleted?",
        "What does the -v flag do in docker compose down -v?",
        "How do I configure a Kubernetes Ingress with TLS certificates?",
    ]

    # Using TestClient as a context manager runs FastAPI's `lifespan` startup/shutdown.
    with TestClient(app) as client:
        health = client.get("/health")
        print("GET /health ->", health.status_code, health.json())

        print("\n=== POST /ask stage-by-stage latency ===")
        for q in queries:
            resp = client.post("/ask", json={"question": q, "k": 5})
            data = resp.json()
            lat = data["latency"]

            print(f"\nQ: {q}")
            print(f"A: {data['answer']}")
            print(
                f"Latency -> embed: {lat['embed_ms']:.2f} ms | "
                f"search: {lat['search_ms']:.2f} ms | "
                f"llm: {lat['llm_ms']:.2f} ms | "
                f"total: {lat['total_ms']:.2f} ms"
            )
            if data["cited_sources"]:
                for s in data["cited_sources"]:
                    print(f"  cited [{s['rank']}] {s['source']} | {s['heading']} (score={s['score']})")
            else:
                print("  cited: none")


if __name__ == "__main__":
    run_latency_check()

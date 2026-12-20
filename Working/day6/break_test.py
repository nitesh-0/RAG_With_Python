"""Day 6: Break it on purpose — run 15 tricky questions across 5 categories and log full prompts.

Run from the Working folder:
    uv run python day6/break_test.py
"""

import json
import sys
from pathlib import Path

from google import genai
from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day3.retrieve import load_index  # noqa: E402
from day4.generate import EMBED_MODEL_NAME, answer  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent
LOG_PATH = OUT_DIR / "prompt_logs.jsonl"
RESULTS_PATH = OUT_DIR / "results.json"

# 15 questions spanning all 5 Day 6 stress-test categories (3 per category).
TEST_CASES = [
    # 1. Paraphrased (same meaning, different words)
    ("paraphrased", "How do I revert my most recent schema change?"),
    ("paraphrased", "How can I expose a private object briefly without opening the whole bucket?"),
    ("paraphrased", "Why do LLMs struggle to find a fact buried inside a huge prompt?"),

    # 2. Exact keywords and commands
    ("exact_command", "What does uv run alembic downgrade -1 do?"),
    ("exact_command", "What does docker compose down -v delete vs docker compose down?"),
    ("exact_command", "When does the API return 401 SESSION_REVOKED_SUSPICIOUS?"),

    # 3. Multi-file (answers span 2 different .md files)
    ("multi_file", "How do I run MinIO inside Docker Compose and connect to it from the backend?"),
    ("multi_file", "What are the differences between attention degradation and lost in the middle?"),
    ("multi_file", "How do Postgres volumes in Docker work together with Alembic migrations?"),

    # 4. Out-of-scope (not in the 12 .md files)
    ("out_of_scope", "How do I configure a Kubernetes Ingress with TLS certificates?"),
    ("out_of_scope", "How do React useEffect cleanup functions prevent memory leaks?"),
    ("out_of_scope", "What is the default port and config for Redis Pub/Sub clusters?"),

    # 5. Vague questions
    ("vague", "How does caching work?"),
    ("vague", "What deletes data?"),
    ("vague", "Why does it get slow?"),
]


if __name__ == "__main__":
    if LOG_PATH.exists():
        LOG_PATH.unlink()

    embeddings, chunks = load_index()
    embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    client = genai.Client()

    results = []
    for i, (category, question) in enumerate(TEST_CASES, start=1):
        res = answer(question, embed_model, embeddings, chunks, client, k=5, log_path=LOG_PATH)

        record = {
            "id": i,
            "category": category,
            "question": question,
            "answer": res["answer"],
            "cited_sources": res["cited_sources"],
            "retrieved": res["retrieved"],
            "latency_ms": res["latency_ms"],
        }
        results.append(record)

        print(f"\n[T{i}] ({category}) {question}")
        print(f"A: {res['answer']}")
        top_ids = []
        for r in res["retrieved"]:
            top_ids.append(f"{r['id']}({r['score']:.3f})")
        print("Retrieved:", ", ".join(top_ids))

    RESULTS_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(results)} results to {RESULTS_PATH}")
    print(f"Saved full prompt logs to {LOG_PATH}")

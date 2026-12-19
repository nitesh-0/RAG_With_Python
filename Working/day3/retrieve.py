"""Day 3: Retrieval — load saved index and run exact cosine search.

Run from the Working folder (after running day3/ingest.py):
    uv run python day3/retrieve.py

Full version with explanations and experiments: Learning/day3/retrieve.py
"""

import json
import time
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
INDEX_DIR = Path(__file__).resolve().parent


# --- 1. Load saved index ----------------------------------------------------
def load_index(index_dir=INDEX_DIR):
    """Load embeddings.npy and chunks.jsonl and verify row alignment."""
    emb_path = index_dir / "embeddings.npy"
    chunks_path = index_dir / "chunks.jsonl"

    embeddings = np.load(emb_path)

    chunks = []
    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                chunks.append(json.loads(line))

    assert len(chunks) == embeddings.shape[0], "index out of sync: chunk count != vector rows"
    assert embeddings.ndim == 2 and embeddings.shape[1] == 384, "expected (N, 384) embeddings"
    return embeddings, chunks


# --- 2. Exact brute-force search --------------------------------------------
def search(query, model, embeddings, chunks, k=5):
    """Return top-k (score, chunk) pairs using one matrix multiplication."""
    query_vec = model.encode([query], normalize_embeddings=True)[0]
    query_vec = np.asarray(query_vec, dtype=np.float32)

    # (N, 384) @ (384,) -> (N,) cosine scores because all vectors have length 1.
    scores = embeddings @ query_vec
    best_indices = np.argsort(scores)[::-1][:k]
    print(best_indices)

    results = []
    for idx in best_indices:
        results.append((float(scores[idx]), chunks[idx]))
    return results


# --- 3. 20 real questions to inspect retrieval ------------------------------
QUESTIONS = [
    "How do I undo my most recent database migration in Alembic?",
    "What does the -v flag do in docker compose down -v?",
    "How do I keep Postgres data when a Docker container is deleted?",
    "Why does uv sync stay cached in a Dockerfile?",
    "What is the difference between a Docker image and a container?",
    "How does MinIO store files using buckets, objects, and keys?",
    "How does the backend serve a private image stored in MinIO?",
    "What happens if someone reuses an old refresh token in JWT auth?",
    "How do I configure alembic/env.py so autogenerate detects new models?",
    "Why do LLMs answer worse when important facts sit in the middle of a prompt?",
    "What are attention sinks and why do early tokens receive high attention?",
    "Why does a relevant token lose influence as 10,000 unrelated tokens are added?",
    "Why does scaled dot-product attention divide by sqrt(d_k)?",
    "What is the difference between prefill and decode in LLM inference?",
    "Why does batching multiple users barely slow down a decode step up to ~150 users?",
    "How does Sentence-T5 create sentence embeddings from a T5 model?",
    "How do Evolution Strategies optimize parameters without backpropagation?",
    "What is the difference between docker run and docker start?",
    "Which command checks the current applied Alembic migration revision?",
    "How do I configure a Kubernetes Ingress with TLS certificates?",  # out-of-scope check
]


def preview(text, max_chars=180):
    """Collapse newlines into spaces so each search hit fits on one readable block."""
    one_line = " ".join(text.split())
    if len(one_line) <= max_chars:
        return one_line
    return one_line[:max_chars] + "..."


if __name__ == "__main__":
    embeddings, chunks = load_index()
    print(f"Loaded index: {len(chunks)} chunks | embeddings {embeddings.shape} ({embeddings.dtype})")

    model = SentenceTransformer(MODEL_NAME)

    for q_num, question in enumerate(QUESTIONS, start=1):
        t0 = time.perf_counter()
        hits = search(question, model, embeddings, chunks, k=5)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        print(f"\n[Q{q_num}] {question}  ({elapsed_ms:.1f} ms)")
        for rank, (score, chunk) in enumerate(hits, start=1):
            heading = chunk["heading"]
            if not heading:
                heading = "-"
            print(f"  {rank}. {score:.3f} | {chunk['id']} | {heading}")
            print(f"     {preview(chunk['text'])}")
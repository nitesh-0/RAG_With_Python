"""
Day 3: Retrieval — Learning copy (read-only).

Longer explanations + experiments. The runnable version is Working/day3/retrieve.py.
Run from the Working folder (after running ingest.py):
    uv run python ../Learning/day3/retrieve.py

Parts:
    1. Loading embeddings.npy + chunks.jsonl with sync checks    (concept 2)
    2. Exact brute-force search: embed query -> @ -> top-k       (concept 3)
    3. Inspecting 20 real queries                                (concept 5)
    Experiments:
    C. Where query-time latency goes: embed vs matrix multiply vs argsort
    D. Neighbor clustering from Day 2's 40-token overlap
    E. Score gaps on in-scope vs out-of-scope questions
"""

import json
import time
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
WORKING_DIR = ROOT_DIR / "Working"
INDEX_DIR = WORKING_DIR / "day3"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


# ===========================================================================
# PART 1: Loading the saved index (concept 2)
# ===========================================================================
def load_index(index_dir=INDEX_DIR):
    """Load embeddings.npy and chunks.jsonl and check that they match row-for-row.

    If chunks.jsonl and embeddings.npy ever drift out of sync (e.g., you
    re-chunked without re-embedding), every returned chunk text will be wrong.
    """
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


# ===========================================================================
# PART 2: Exact brute-force search (concept 3)
# ===========================================================================
def search(query, model, embeddings, chunks, k=5):
    """Compare query against every stored chunk vector and return top-k.

    Step 1: Embed the 1 query -> shape (384,), normalized to length 1.
    Step 2: scores = embeddings @ query_vec -> shape (N,).
            For 609 chunks, this is 609 * 384 = 233,856 multiplications.
            Because every vector has length 1, dot product == cosine similarity.
    Step 3: Take top-k indices and fetch chunks[idx].
    """
    query_vec = model.encode([query], normalize_embeddings=True)[0]
    query_vec = np.asarray(query_vec, dtype=np.float32)

    scores = embeddings @ query_vec
    best_indices = np.argsort(scores)[::-1][:k]

    results = []
    for idx in best_indices:
        results.append((float(scores[idx]), chunks[idx]))
    return results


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
    "How do I configure a Kubernetes Ingress with TLS certificates?",
]


# ===========================================================================
# EXPERIMENTS
# ===========================================================================
def experiment_c_latency_breakdown(model, embeddings, queries):
    """C. Measure query embedding time vs matrix multiplication vs argsort."""
    print("\n=== C. Where latency goes per query ===")
    embed_times = []
    matmul_times = []
    sort_times = []

    for q in queries:
        t0 = time.perf_counter()
        q_vec = model.encode([q], normalize_embeddings=True)[0]
        q_vec = np.asarray(q_vec, dtype=np.float32)
        t1 = time.perf_counter()

        scores = embeddings @ q_vec
        t2 = time.perf_counter()

        _ = np.argsort(scores)[::-1][:5]
        t3 = time.perf_counter()

        embed_times.append((t1 - t0) * 1000)
        matmul_times.append((t2 - t1) * 1000)
        sort_times.append((t3 - t2) * 1000)

    print(f"  Avg query encode:      {sum(embed_times) / len(embed_times):.2f} ms")
    print(f"  Avg matrix multiply @: {sum(matmul_times) / len(matmul_times):.4f} ms")
    print(f"  Avg argsort top-5:     {sum(sort_times) / len(sort_times):.4f} ms")


def experiment_d_neighbor_clustering(model, embeddings, chunks, queries, k=5):
    """D. How often adjacent chunks (same file, position +/- 1) both land in top-k."""
    print("\n=== D. Adjacent-chunk clustering from 40-token overlap ===")
    queries_with_neighbors = 0

    for q in queries:
        hits = search(q, model, embeddings, chunks, k=k)
        found_adjacent = False
        for i in range(len(hits)):
            for j in range(i + 1, len(hits)):
                c1 = hits[i][1]
                c2 = hits[j][1]
                if c1["source"] == c2["source"] and abs(c1["position"] - c2["position"]) == 1:
                    found_adjacent = True
        if found_adjacent:
            queries_with_neighbors += 1

    print(f"  {queries_with_neighbors} of {len(queries)} queries had adjacent chunks together in top-{k}")


def experiment_e_score_gaps(model, embeddings, chunks):
    """E. Compare top-5 scores for an in-scope question vs an out-of-scope question."""
    print("\n=== E. Score pattern: in-scope vs out-of-scope ===")
    sample_queries = [
        ("In-scope (Docker volumes)", QUESTIONS[2]),
        ("Exact flag (-v)", QUESTIONS[1]),
        ("Out-of-scope (Kubernetes)", QUESTIONS[19]),
    ]

    for label, q in sample_queries:
        hits = search(q, model, embeddings, chunks, k=5)
        score_list = []
        for score, _ in hits:
            score_list.append(f"{score:.3f}")
        print(f"  {label:<28} scores={score_list}  top1={hits[0][1]['id']}")


if __name__ == "__main__":
    embeddings, chunks = load_index()
    print(f"Loaded {len(chunks)} chunks | embeddings {embeddings.shape} ({embeddings.dtype})")

    model = SentenceTransformer(MODEL_NAME)

    experiment_c_latency_breakdown(model, embeddings, QUESTIONS)
    experiment_d_neighbor_clustering(model, embeddings, chunks, QUESTIONS, k=5)
    experiment_e_score_gaps(model, embeddings, chunks)

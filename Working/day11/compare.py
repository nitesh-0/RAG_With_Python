"""Day 11: Measure quality gain AND extra latency of cross-encoder reranking.

Pipeline compared:
  1. vector_minilm           (Day 8)
  2. minmax_a0.5             (Day 10 winner, pool_k=30)
  3. minmax_a0.5 + rerank    (Stage 1: minmax_a0.5 top-30 -> Stage 2: CrossEncoder)

Run from the Working folder:
    uv run python day11/compare.py
"""

import json
import sys
import time
from pathlib import Path

from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import load_docs  # noqa: E402
from day3.ingest import embed_chunks  # noqa: E402
from day8.chunkers import chunk_heading_recursive_all  # noqa: E402
from day9.bm25 import BM25Index  # noqa: E402
from day10.hybrid import make_hybrid_search, minmax_fuse  # noqa: E402
from day11.rerank import RERANK_MODEL_NAME, load_reranker, rerank  # noqa: E402
from eval.eval_retrieval import (  # noqa: E402
    QUESTIONS_PATH,
    evaluate,
    question_match_rank,
    search_quiet,
)

EMBED_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
POOL_K = 30
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"
WATCH_IDS = [1, 2, 3, 4, 7, 10, 14, 15, 16, 23, 29, 30, 31]


def avg_ms(values):
    return round(sum(values) / len(values), 2) if values else 0.0


def p95_ms(values):
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(0.95 * len(ordered)))
    return round(ordered[idx], 2)


def print_summary(results, latency, recall_at_30, oos_query, oos_hits):
    print(f"\n=== Day 11 Reranking Comparison (417 chunks, pool_k={POOL_K}) ===")
    header = f"{'Retriever':<26} {'hit@1':>6} {'hit@3':>6} {'hit@5':>6} {'hit@10':>6} {'MRR@10':>7}"
    print(header)
    print("-" * len(header))
    for name, r in results.items():
        m = r["metrics"]
        print(
            f"{name:<26} {m['hit@1']:>6.3f} {m['hit@3']:>6.3f} "
            f"{m['hit@5']:>6.3f} {m['hit@10']:>6.3f} {r['mrr@10']:>7.3f}"
        )

    print("\n=== Per-Category (hit@5 / MRR@10) ===")
    for name, r in results.items():
        cats = " | ".join(
            f"{cat}: {st['hit@5']:.3f}/{st['mrr']:.3f}"
            for cat, st in r["by_category"].items()
        )
        print(f"{name:<26} -> {cats}")

    print("\n=== Rank Comparison on Key Queries ===")
    cols = list(results.keys())
    print(f"{'QID':<5} " + " ".join(f"{c:>22}" for c in cols))
    print("-" * (6 + 23 * len(cols)))
    by_name = {c: {d["id"]: d["rank"] for d in results[c]["details"]} for c in cols}
    for qid in WATCH_IDS:
        vals = [str(by_name[c][qid]) for c in cols]
        print(f"Q{qid:<4} " + " ".join(f"{v:>22}" for v in vals))

    print("\n=== Stage 1 recall@30 (ceiling for reranking) ===")
    print(f"  In top-30: {recall_at_30['hits']}/{recall_at_30['total']} ({recall_at_30['rate']:.3f})")
    print(f"  Missing from top-30 (reranker cannot rescue): {recall_at_30['missed_ids']}")

    print("\n=== Warm Latency per Query (CPU, ms) ===")
    for stage, stats in latency.items():
        print(f"  {stage:<22} avg={stats['avg_ms']:>7.2f} ms | p95={stats['p95_ms']:>7.2f} ms")

    print(f"\n=== Out-of-scope raw cross-encoder logits: {oos_query!r} ===")
    for rank, (score, chunk) in enumerate(oos_hits, start=1):
        print(f"  {rank}. logit={score:6.2f} | {chunk['id']} | {chunk['heading']}")


if __name__ == "__main__":
    docs = load_docs()
    chunks = chunk_heading_recursive_all(docs, max_tokens=200)
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(docs)} docs -> {len(chunks)} chunks | {len(questions)} questions")

    embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    embeddings = embed_chunks(chunks, embed_model, batch_size=32)
    bm25_index = BM25Index(chunks, k1=1.5, b=0.75)

    print(f"Loading cross-encoder: {RERANK_MODEL_NAME} ...")
    reranker = load_reranker(RERANK_MODEL_NAME)

    def vec_fn(q, k):
        return search_quiet(q, embed_model, embeddings, chunks, k=k)

    def fuse_05(v, b, top_k):
        return minmax_fuse(v, b, alpha=0.5, top_k=top_k)

    hybrid_fn = make_hybrid_search(vec_fn, bm25_index.search, fuse_05, pool_k=POOL_K)

    # Warm up both models once so cold-start overhead doesn't skew latency numbers.
    warm_hits = hybrid_fn("docker volume", k=POOL_K)
    rerank("docker volume", warm_hits, reranker, top_k=5)

    # Track per-query Stage 1 and Stage 2 latencies and Stage 1 recall@30.
    stage1_times = []
    rerank_times = []
    total_times = []
    stage1_top30_by_q = {}

    def hybrid_and_rerank(query, k=10):
        t0 = time.perf_counter()
        candidates = hybrid_fn(query, k=POOL_K)
        t1 = time.perf_counter()
        reranked = rerank(query, candidates, reranker, top_k=k)
        t2 = time.perf_counter()

        stage1_times.append((t1 - t0) * 1000)
        rerank_times.append((t2 - t1) * 1000)
        total_times.append((t2 - t0) * 1000)
        stage1_top30_by_q[query] = candidates
        return reranked

    results = {
        "vector_minilm": evaluate(questions, chunks=chunks, ks=(1, 3, 5, 10), max_k=10, search_fn=vec_fn),
        "minmax_a0.5": evaluate(questions, chunks=chunks, ks=(1, 3, 5, 10), max_k=10, search_fn=hybrid_fn),
        "minmax_a0.5_rerank": evaluate(questions, chunks=chunks, ks=(1, 3, 5, 10), max_k=10, search_fn=hybrid_and_rerank),
    }

    # Check Stage 1 recall@30 (upper bound of what the reranker can ever achieve).
    in_scope = [q for q in questions if q["category"] != "out_of_scope"]
    missed_30 = []
    for q in in_scope:
        r30 = question_match_rank(stage1_top30_by_q[q["question"]], q["expected"])
        if r30 is None:
            missed_30.append(f"Q{q['id']}")
    recall_at_30 = {
        "hits": len(in_scope) - len(missed_30),
        "total": len(in_scope),
        "rate": round((len(in_scope) - len(missed_30)) / len(in_scope), 4),
        "missed_ids": missed_30,
    }

    latency = {
        "stage1_hybrid_30": {"avg_ms": avg_ms(stage1_times), "p95_ms": p95_ms(stage1_times)},
        "stage2_rerank_30": {"avg_ms": avg_ms(rerank_times), "p95_ms": p95_ms(rerank_times)},
        "total_retrieve_rerank": {"avg_ms": avg_ms(total_times), "p95_ms": p95_ms(total_times)},
    }

    # Show raw logit behavior on an out-of-scope query.
    oos_query = "How do I configure Kubernetes Ingress with TLS certificates?"
    oos_candidates = hybrid_fn(oos_query, k=POOL_K)
    oos_hits = rerank(oos_query, oos_candidates, reranker, top_k=3)

    print_summary(results, latency, recall_at_30, oos_query, oos_hits)

    payload = {
        "n_chunks": len(chunks),
        "pool_k": POOL_K,
        "rerank_model": RERANK_MODEL_NAME,
        "results": results,
        "recall_at_30": recall_at_30,
        "latency_ms": latency,
        "out_of_scope_sample": {
            "query": oos_query,
            "top3": [{"logit": round(s, 4), "id": c["id"], "heading": c["heading"]} for s, c in oos_hits],
        },
    }
    RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved results to {RESULTS_PATH}")

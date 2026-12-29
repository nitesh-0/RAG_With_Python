
"""Day 10: Compare Vector vs BM25 vs RRF (k=60) vs weighted min-max (alpha=0.3, 0.5, 0.7).

Run from the Working folder:
    HF_HUB_OFFLINE=1 uv run python day10/compare.py
"""

import json
import sys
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
# from day10.hybrid import rrf_fuse  # commented out — minmax_a0.5 won
from eval.eval_retrieval import QUESTIONS_PATH, evaluate, search_quiet  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
POOL_K = 30
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"
WATCH_IDS = [1, 2, 3, 4, 7, 10, 14, 15, 16, 23, 29, 30, 31]


def print_summary(results):
    print(f"\n=== Day 10 Hybrid Search Comparison (417 chunks, pool_k={POOL_K}) ===")
    header = f"{'Retriever':<24} {'hit@1':>6} {'hit@3':>6} {'hit@5':>6} {'hit@10':>6} {'MRR@10':>7}"
    print(header)
    print("-" * len(header))

    for name, r in results.items():
        m = r["metrics"]
        print(
            f"{name:<24} {m['hit@1']:>6.3f} {m['hit@3']:>6.3f} "
            f"{m['hit@5']:>6.3f} {r['mrr@10']:>7.3f}"
        )

    print("\n=== Per-Category (hit@5 / MRR@10) ===")
    for name, r in results.items():
        cats = " | ".join(
            f"{cat}: {st['hit@5']:.3f}/{st['mrr']:.3f}"
            for cat, st in r["by_category"].items()
        )
        print(f"{name:<24} -> {cats}")

    print("\n=== Rank Comparison on Key Disagreement & Miss Queries ===")
    cols = list(results.keys())
    print(f"{'QID':<5} " + " ".join(f"{c:>14}" for c in cols))
    print("-" * (6 + 15 * len(cols)))

    by_name = {c: {d["id"]: d["rank"] for d in results[c]["details"]} for c in cols}

    for qid in WATCH_IDS:
        vals = [str(by_name[c][qid]) for c in cols]
        print(f"Q{qid:<4} " + " ".join(f"{v:>14}" for v in vals))


# --------------------------------------------------
# Retriever functions (replacing lambda functions)
# --------------------------------------------------

def vec_fn(q, k):
    return search_quiet(q, model, embeddings, chunks, k=k)


# def rrf_fusion(v, b, top_k):
#     return rrf_fuse(v, b, k_rrf=60, top_k=top_k)


# def minmax_fusion_03(v, b, top_k):
#     return minmax_fuse(v, b, alpha=0.3, top_k=top_k)


def minmax_fusion_05(v, b, top_k):
    return minmax_fuse(v, b, alpha=0.5, top_k=top_k)


# def minmax_fusion_07(v, b, top_k):
#     return minmax_fuse(v, b, alpha=0.7, top_k=top_k)


if __name__ == "__main__":
    docs = load_docs()
    chunks = chunk_heading_recursive_all(docs, max_tokens=200)
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))

    print(f"Loaded {len(docs)} docs -> {len(chunks)} chunks | {len(questions)} questions")

    model = SentenceTransformer(MODEL_NAME)
    embeddings = embed_chunks(chunks, model, batch_size=32)
    bm25_index = BM25Index(chunks, k1=1.5, b=0.75)

    bm25_fn = bm25_index.search

    # Winner kept active: minmax_a0.5 (with standalone Vector & BM25 for reference).
    # Other tested hybrid methods are commented out below, not deleted.
    retrievers = {
        "vector_minilm": vec_fn,
        "bm25_okapi": bm25_fn,

        # "hybrid_rrf_k60": make_hybrid_search(
        #     vec_fn, bm25_fn, rrf_fusion, pool_k=POOL_K
        # ),

        # "minmax_a0.3": make_hybrid_search(
        #     vec_fn, bm25_fn, minmax_fusion_03, pool_k=POOL_K
        # ),

        "minmax_a0.5": make_hybrid_search(
            vec_fn, bm25_fn, minmax_fusion_05, pool_k=POOL_K
        ),

        # "minmax_a0.7": make_hybrid_search(
        #     vec_fn, bm25_fn, minmax_fusion_07, pool_k=POOL_K
        # ),
    }

    results = {}

    for name, fn in retrievers.items():
        results[name] = evaluate(
            questions,
            chunks=chunks,
            ks=(1, 3, 5, 10),
            max_k=10,
            search_fn=fn
        )

    print_summary(results)

    RESULTS_PATH.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8"
    )

    print(f"\nSaved results to {RESULTS_PATH}")

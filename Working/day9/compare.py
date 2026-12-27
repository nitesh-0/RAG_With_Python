"""Day 9: Compare BM25-only vs Vector-only (MiniLM) on the exact same 417 chunks.

Run from the Working folder:
    HF_HUB_OFFLINE=1 uv run python day9/compare.py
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
from eval.eval_retrieval import QUESTIONS_PATH, evaluate  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"


# --- 1. Sort questions into the 4 disagreement buckets (top-5) --------------
def build_disagreements(vec_details, bm25_details):
    """Group each question into both_hit, bm25_only, vector_only, or both_miss."""
    bm25_by_id = {d["id"]: d for d in bm25_details}
    buckets = {
        "both_hit": [],
        "bm25_only": [],
        "vector_only": [],
        "both_miss": [],
    }
    bm25_higher_rank = []
    vec_higher_rank = []

    for v in vec_details:
        b = bm25_by_id[v["id"]]
        vr, br = v["rank"], b["rank"]
        v_hit = vr is not None and vr <= 5
        b_hit = br is not None and br <= 5
        label = f"Q{v['id']} ({v['category']}): vec={vr}, bm25={br}"

        if v_hit and b_hit:
            buckets["both_hit"].append(label)
        elif b_hit and not v_hit:
            buckets["bm25_only"].append(label)
        elif v_hit and not b_hit:
            buckets["vector_only"].append(label)
        else:
            buckets["both_miss"].append(label)

        # Also track strict rank wins across top-10 (shows tie-breaking potential for Day 10).
        v_key = vr if vr is not None else 999
        b_key = br if br is not None else 999
        if b_key < v_key:
            bm25_higher_rank.append(f"Q{v['id']} (vec={vr}, bm25={br})")
        elif v_key < b_key:
            vec_higher_rank.append(f"Q{v['id']} (vec={vr}, bm25={br})")

    return buckets, bm25_higher_rank, vec_higher_rank


def print_report(vec_res, bm25_res, buckets, bm25_higher, vec_higher):
    print("\n=== Day 9: Vector (MiniLM) vs BM25 (same 417 hr_200_source_heading chunks) ===")
    header = f"{'Retriever':<22} {'hit@1':>6} {'hit@3':>6} {'hit@5':>6} {'hit@10':>6} {'MRR@10':>7}"
    print(header)
    print("-" * len(header))
    for name, r in [("vector_minilm", vec_res), ("bm25_okapi", bm25_res)]:
        m = r["metrics"]
        print(
            f"{name:<22} {m['hit@1']:>6.3f} {m['hit@3']:>6.3f} "
            f"{m['hit@5']:>6.3f} {m['hit@10']:>6.3f} {r['mrr@10']:>7.3f}"
        )

    print("\n=== Per-Category (hit@5 / MRR@10) ===")
    for name, r in [("vector_minilm", vec_res), ("bm25_okapi", bm25_res)]:
        cats = " | ".join(
            f"{cat}: {st['hit@5']:.3f}/{st['mrr']:.3f}"
            for cat, st in r["by_category"].items()
        )
        print(f"{name:<22} -> {cats}")

    print("\n=== Top-5 Disagreement Buckets ===")
    for key, title in [
        ("both_hit", "Both hit"),
        ("bm25_only", "BM25 wins (Vector missed)"),
        ("vector_only", "Vector wins (BM25 missed)"),
        ("both_miss", "Both miss"),
    ]:
        items = buckets[key]
        print(f"\n{title}: {len(items)}")
        for item in items:
            print(f"  - {item}")

    print(f"\nStrict rank wins in top-10 -> BM25 higher: {len(bm25_higher)} | Vector higher: {len(vec_higher)}")
    print(f"  BM25 higher:   {', '.join(bm25_higher) or 'none'}")
    print(f"  Vector higher: {', '.join(vec_higher) or 'none'}")

    vec_scores = [d["top1_score"] for d in vec_res["details"]]
    bm25_scores = [d["top1_score"] for d in bm25_res["details"]]
    print("\n=== Raw top-1 score scale across all 31 queries (why Day 10 needs RRF) ===")
    print(f"  Vector cosine: min={min(vec_scores):.3f} | max={max(vec_scores):.3f}")
    print(f"  BM25 Okapi:    min={min(bm25_scores):.3f} | max={max(bm25_scores):.3f}")


if __name__ == "__main__":
    docs = load_docs()
    chunks = chunk_heading_recursive_all(docs, max_tokens=200)
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(docs)} docs -> {len(chunks)} chunks | {len(questions)} questions")

    # Build vector index in memory (same Day 8 winning chunks).
    model = SentenceTransformer(MODEL_NAME)
    embeddings = embed_chunks(chunks, model, batch_size=32)

    # Build BM25 index over the exact same chunks.
    bm25_index = BM25Index(chunks, k1=1.5, b=0.75)

    vec_res = evaluate(questions, model=model, embeddings=embeddings, chunks=chunks, ks=(1, 3, 5, 10), max_k=10)
    bm25_res = evaluate(questions, chunks=chunks, ks=(1, 3, 5, 10), max_k=10, search_fn=bm25_index.search)

    buckets, bm25_higher, vec_higher = build_disagreements(vec_res["details"], bm25_res["details"])
    print_report(vec_res, bm25_res, buckets, bm25_higher, vec_higher)

    payload = {
        "n_chunks": len(chunks),
        "vector_minilm": vec_res,
        "bm25_okapi": bm25_res,
        "buckets_top5": buckets,
        "strict_rank_wins_top10": {
            "bm25_higher": bm25_higher,
            "vector_higher": vec_higher,
        },
    }
    RESULTS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved comparison to {RESULTS_PATH}")

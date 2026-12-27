"""Day 7: Retrieval evaluation — compute hit@1, hit@3, hit@5, hit@10, and MRR.

Run from the Working folder:
    uv run python eval/eval_retrieval.py
"""

import json
import sys
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day3.retrieve import INDEX_DIR, load_index  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS_PATH = EVAL_DIR / "questions.json"
BASELINE_PATH = EVAL_DIR / "baseline_day7.json"


# --- 1. Helpers -------------------------------------------------------------
def search_quiet(query, model, embeddings, chunks, k=10):
    """Exact cosine search without printing indices."""
    query_vec = model.encode([query], normalize_embeddings=True)[0]
    query_vec = np.asarray(query_vec, dtype=np.float32)

    scores = embeddings @ query_vec
    best_indices = np.argsort(scores)[::-1][:k]

    results = []
    for idx in best_indices:
        results.append((float(scores[idx]), chunks[idx]))
    return results


def first_match_rank(hits, source, snippet):
    """Return 1-based rank of first chunk matching (source, snippet), or None."""
    needle = snippet.lower()
    for rank, (_score, chunk) in enumerate(hits, start=1):
        if chunk["source"] == source and needle in chunk["text"].lower():
            return rank
    return None


def question_match_rank(hits, expected_list):
    """For 1 or more required (source, snippet) pairs, return max first-match rank.
    Returns None if any required pair is missing from hits.
    """
    ranks = []
    for target in expected_list:
        r = first_match_rank(hits, target["source"], target["snippet"])
        if r is None:
            return None
        ranks.append(r)
    return max(ranks)


# --- 2. Evaluate retrieval --------------------------------------------------
def evaluate(questions, model=None, embeddings=None, chunks=None, ks=(1, 3, 5, 10), max_k=10, search_fn=None):
    """Score any retriever over in-scope questions with hit@k and MRR.
    Pass search_fn(query, k) directly, or pass (model, embeddings, chunks) for vector search.
    """
    if search_fn is None:
        search_fn = lambda q, k: search_quiet(q, model, embeddings, chunks, k=k)  # noqa: E731

    in_scope = []
    for q in questions:
        if q["category"] != "out_of_scope":
            in_scope.append(q)

    hit_counts = {}
    for k in ks:
        hit_counts[k] = 0

    rr_sum = 0.0
    per_category = {}
    details = []

    for q in in_scope:
        hits = search_fn(q["question"], max_k)
        rank = question_match_rank(hits, q["expected"])

        for k in ks:
            if rank is not None and rank <= k:
                hit_counts[k] += 1

        if rank is not None:
            rr = 1.0 / rank
        else:
            rr = 0.0
        rr_sum += rr

        cat = q["category"]
        if cat not in per_category:
            per_category[cat] = {"n": 0, "hit5": 0, "rr_sum": 0.0}
        per_category[cat]["n"] += 1
        if rank is not None and rank <= 5:
            per_category[cat]["hit5"] += 1
        per_category[cat]["rr_sum"] += rr

        top_ids = []
        for _score, chunk in hits[:5]:
            top_ids.append(chunk["id"])

        details.append({
            "id": q["id"],
            "category": cat,
            "question": q["question"],
            "rank": rank,
            "rr": round(rr, 4),
            "top1_score": round(hits[0][0], 4) if hits else 0.0,
            "top5_ids": top_ids,
        })

    n = len(in_scope)
    hit_rates = {}
    for k in ks:
        hit_rates[f"hit@{k}"] = round(hit_counts[k] / n, 4)

    category_summary = {}
    for cat, stats in per_category.items():
        category_summary[cat] = {
            "count": stats["n"],
            "hit@5": round(stats["hit5"] / stats["n"], 4),
            "mrr": round(stats["rr_sum"] / stats["n"], 4),
        }

    return {
        "n_in_scope": n,
        "n_chunks": len(chunks) if chunks is not None else None,
        "metrics": hit_rates,
        "mrr@10": round(rr_sum / n, 4),
        "by_category": category_summary,
        "details": details,
    }


def print_report(report):    

    print("\nMissed top-5:")
    misses = 0
    for d in report["details"]:
        if d["rank"] is None or d["rank"] > 5:
            misses += 1
            rank_label = f"rank {d['rank']}" if d["rank"] is not None else "MISS (>10)"
            print(f"  [Q{d['id']}] ({d['category']}) {rank_label} | {d['question']}")
    if misses == 0:
        print("  None!")


if __name__ == "__main__":
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    embeddings, chunks = load_index(INDEX_DIR)
    model = SentenceTransformer(MODEL_NAME)

    report = evaluate(questions, model, embeddings, chunks, ks=(1, 3, 5, 10), max_k=10)
    print_report(report)

    BASELINE_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved baseline to {BASELINE_PATH}")

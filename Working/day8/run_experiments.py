"""Day 8: Run chunking experiments against the exact same eval set and model.

Run from the Working folder:
    HF_HUB_OFFLINE=1 uv run python day8/run_experiments.py
"""

import json
import sys
from pathlib import Path

from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import BAD_CHUNK_FLAGS, MAX_TOKENS, chunk_all, count_tokens, load_docs  # noqa: E402
from day3.ingest import embed_chunks  # noqa: E402
from day8.chunkers import chunk_heading_recursive_all  # noqa: E402
from eval.eval_retrieval import QUESTIONS_PATH, evaluate  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"

# Locked Day 8 comparison: Day 7 baseline vs winning hr_200_source_heading.
EXPERIMENTS = [
    {
        "name": "fixed_200_40 (baseline)",
        "build": lambda docs: chunk_all(docs, size=200, overlap=40),
    },
    {
        "name": "hr_200_source_heading",
        "build": lambda docs: chunk_heading_recursive_all(docs, max_tokens=200),
    },
]


# --- 1. Health checks on the generated chunks -------------------------------
def check_chunks(chunks, questions):
    """Count token stats, Day 2 bad-chunk flags, and any eval snippets split apart."""
    sizes = [count_tokens(c["text"]) for c in chunks]
    max_tok = max(sizes)
    assert max_tok <= MAX_TOKENS, f"Found chunk over {MAX_TOKENS} tokens: {max_tok}"

    flags = {}
    for flag_name, check_fn in BAD_CHUNK_FLAGS.items():
        flags[flag_name] = sum(1 for c in chunks if check_fn(c["text"]))

    # Verify each expected (source, snippet) still lives intact inside at least one chunk.
    broken = []
    for q in questions:
        if q["category"] == "out_of_scope":
            continue
        for target in q["expected"]:
            needle = target["snippet"].lower()
            found = any(
                c["source"] == target["source"] and needle in c["text"].lower()
                for c in chunks
            )
            if not found:
                broken.append({"id": q["id"], "source": target["source"], "snippet": target["snippet"]})

    return {
        "n_chunks": len(chunks),
        "avg_tokens": round(sum(sizes) / len(sizes), 1),
        "max_tokens": max_tok,
        "flags": flags,
        "broken_snippets": broken,
    }


# --- 2. Compare each run against the baseline question by question ----------
def diff_vs_baseline(base_details, new_details):
    """Return questions that entered/left top-5 and exact rank changes."""
    base_by_id = {d["id"]: d for d in base_details}
    wins = []
    regressions = []
    rank_moves = []

    for d in new_details:
        old = base_by_id[d["id"]]
        old_r = old["rank"]
        new_r = d["rank"]
        old_hit5 = old_r is not None and old_r <= 5
        new_hit5 = new_r is not None and new_r <= 5

        if new_hit5 and not old_hit5:
            wins.append(f"Q{d['id']} ({old_r}->{new_r})")
        elif old_hit5 and not new_hit5:
            regressions.append(f"Q{d['id']} ({old_r}->{new_r})")

        if old_r != new_r:
            rank_moves.append(f"Q{d['id']}: {old_r} -> {new_r}")

    return {"entered_top5": wins, "left_top5": regressions, "all_rank_moves": rank_moves}





if __name__ == "__main__":
    docs = load_docs()
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    model = SentenceTransformer(MODEL_NAME)

    all_results = []
    baseline_details = None

    for exp in EXPERIMENTS:
        print(f"\nRunning: {exp['name']} ...")
        chunks = exp["build"](docs)
        stats = check_chunks(chunks, questions)
        embeddings = embed_chunks(chunks, model, batch_size=32)
        eval_report = evaluate(questions, model, embeddings, chunks, ks=(1, 3, 5, 10), max_k=10)

        entry = {
            "name": exp["name"],
            "chunk_stats": stats,
            "eval": eval_report,
        }
        if baseline_details is None:
            baseline_details = eval_report["details"]
        else:
            entry["diff_vs_baseline"] = diff_vs_baseline(baseline_details, eval_report["details"])

        all_results.append(entry)

    RESULTS_PATH.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print(f"\nSaved full results to {RESULTS_PATH}")

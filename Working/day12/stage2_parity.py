"""Day 12, Stage 2: Verify Chroma cosine search matches NumPy eval scores.

Run from the Working folder (after stage1_basic.py):
    HF_HUB_OFFLINE=1 uv run python day12/stage2_parity.py
"""

import json
import sys
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import load_docs  # noqa: E402
from day3.ingest import embed_chunks  # noqa: E402
from day8.chunkers import chunk_heading_recursive_all  # noqa: E402
from eval.eval_retrieval import QUESTIONS_PATH, evaluate, search_quiet  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DB_DIR = Path(__file__).resolve().parent / "chroma_db"


# 1. Chroma search helper (returns same (score, chunk) shape as NumPy search)
def search_chroma(query, k=10):
    query_vec = model.encode(
        [query],
        normalize_embeddings=True,
    )[0]

    res = collection.query(
        query_embeddings=[query_vec.tolist()],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    hits = []
    for cid, doc, meta, dist in zip(
        res["ids"][0],
        res["documents"][0],
        res["metadatas"][0],
        res["distances"][0],
    ):
        sim = 1.0 - float(dist)
        hits.append((sim, {
            "id": cid,
            "text": doc,
            "source": meta["source"],
            "heading": meta["heading"],
            "position": meta["position"],
        }))
    return hits


def search_numpy(query, k=10):
    return search_quiet(query, model, vectors, chunks, k=k)


if __name__ == "__main__":
    # 2. Load docs, questions, model and existing Chroma collection
    docs = load_docs()
    chunks = chunk_heading_recursive_all(docs, max_tokens=200)
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))

    model = SentenceTransformer(MODEL_NAME)
    vectors = embed_chunks(chunks, model, batch_size=32)

    client = chromadb.PersistentClient(path=str(DB_DIR))
    collection = client.get_collection(name="rag_chunks")

    print(f"Chunks in Chroma: {collection.count()} | Eval questions: {len(questions)}")

    # 3. Evaluate NumPy vs Chroma on the exact same questions
    numpy_res = evaluate(questions, chunks=chunks, ks=(1, 3, 5, 10), max_k=10, search_fn=search_numpy)
    chroma_res = evaluate(questions, chunks=chunks, ks=(1, 3, 5, 10), max_k=10, search_fn=search_chroma)

    # 4. Print clean side-by-side table
    print(f"\n{'Retriever':<16} {'hit@1':>6} {'hit@3':>6} {'hit@5':>6} {'hit@10':>6} {'MRR@10':>7}")
    print("-" * 52)
    for name, res in [("NumPy", numpy_res), ("Chroma", chroma_res)]:
        m = res["metrics"]
        print(
            f"{name:<16} {m['hit@1']:>6.3f} {m['hit@3']:>6.3f} "
            f"{m['hit@5']:>6.3f} {m['hit@10']:>6.3f} {res['mrr@10']:>7.3f}"
        )

    # 5. Check if any single question changed rank
    rank_diffs = []
    for n_det, c_det in zip(numpy_res["details"], chroma_res["details"]):
        if n_det["rank"] != c_det["rank"]:
            rank_diffs.append(f"Q{n_det['id']}: NumPy={n_det['rank']} vs Chroma={c_det['rank']}")

    print(f"\nRank differences across all 31 questions: {len(rank_diffs)}")
    for diff in rank_diffs:
        print(f"  {diff}")

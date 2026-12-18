"""Day 3: Indexing — load Day 2 chunks, embed in batches, and save to disk.

Run from the Working folder:
    uv run python day3/ingest.py

Full version with explanations and experiments: Learning/day3/ingest.py
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import chunk_all, load_docs  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
OUT_DIR = Path(__file__).resolve().parent


# --- 1. Embed chunks in batches ---------------------------------------------
def embed_chunks(chunks, model, batch_size=32):
    """Embed chunk texts -> float32 NumPy array of shape (len(chunks), 384)."""
    texts = []
    for c in chunks:
        texts.append(c["text"])

    vectors = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=True,
    )
    # Force float32 (4 bytes per number) so size and dtype are explicit.
    return np.asarray(vectors, dtype=np.float32)


# --- 2. Save index to disk --------------------------------------------------
def save_index(chunks, embeddings, out_dir=OUT_DIR):
    """Save aligned embeddings.npy and chunks.jsonl in out_dir.
    Row i of embeddings.npy must match line i of chunks.jsonl.
    """
    assert len(chunks) == embeddings.shape[0], "chunk count and vector rows must match"

    emb_path = out_dir / "embeddings.npy"
    chunks_path = out_dir / "chunks.jsonl"

    np.save(emb_path, embeddings)

    with chunks_path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    return emb_path, chunks_path


if __name__ == "__main__":
    t0 = time.perf_counter()

    docs = load_docs()
    chunks = chunk_all(docs, size=200, overlap=40)
    print(f"Loaded {len(docs)} documents -> {len(chunks)} chunks")

    model = SentenceTransformer(MODEL_NAME)
    t_embed_start = time.perf_counter()
    embeddings = embed_chunks(chunks, model, batch_size=32)
    t_embed = time.perf_counter() - t_embed_start

    emb_path, chunks_path = save_index(chunks, embeddings)

    emb_kb = emb_path.stat().st_size / 1024
    chunks_kb = chunks_path.stat().st_size / 1024
    total_time = time.perf_counter() - t0

    print(f"Embeddings shape: {embeddings.shape} | dtype: {embeddings.dtype}")
    print(f"Saved {emb_path.name}: {emb_kb:.1f} KB")
    print(f"Saved {chunks_path.name}: {chunks_kb:.1f} KB")
    print(f"Embed time: {t_embed:.2f}s | Total ingest time: {total_time:.2f}s")

"""
Day 3: Indexing — Learning copy (read-only).

Longer explanations + experiments. The runnable version is Working/day3/ingest.py.
Run from the Working folder:
    uv run python ../Learning/day3/ingest.py

Parts:
    1. Loading Day 2 chunks without re-writing chunking logic  (concept 1)
    2. Batched embedding into a (N, 384) float32 matrix         (concept 1)
    3. Saving aligned embeddings.npy and chunks.jsonl           (concept 2)
    Experiments:
    A. Batch size sweep: batch_size=1 vs 8 vs 32 vs 64
    B. File size check: binary float32 (.npy) vs JSON text overhead
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
WORKING_DIR = ROOT_DIR / "Working"
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import chunk_all, load_docs  # noqa: E402

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
OUT_DIR = WORKING_DIR / "day3"


# ===========================================================================
# PART 1 + 2: Batched embedding (concept 1)
# ===========================================================================
def embed_chunks(chunks, model, batch_size=32, show_progress_bar=True):
    """Turn N chunk dictionaries into a (N, 384) float32 NumPy array.

    Why this belongs at ingest time:
      MiniLM is a bi-encoder. A chunk's vector depends ONLY on that chunk's
      text, never on any user question. Computing all 609 vectors once here
      means query time only runs the model on the single incoming question.

    Why batching matters:
      With batch_size=32, MiniLM packs 32 chunks into one (32, L) tensor,
      pads shorter chunks up to the longest chunk in THAT batch (ignored by
      mean pooling via the attention mask), and runs all 32 through the 6
      encoder layers in parallel.
    """
    texts = []
    for c in chunks:
        texts.append(c["text"])

    vectors = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=show_progress_bar,
    )
    # 1 float32 = 4 bytes -> 1 chunk vector = 384 * 4 = 1,536 bytes.
    return np.asarray(vectors, dtype=np.float32)


# ===========================================================================
# PART 3: Saving embeddings.npy and chunks.jsonl (concept 2)
# ===========================================================================
def save_index(chunks, embeddings, out_dir=OUT_DIR):
    """Write the two aligned index files to disk.

    Why two files instead of putting vectors inside JSON:
      - embeddings.npy stores raw 4-byte float32 numbers (~935 KB for 609 chunks).
        np.load reads those bytes straight into RAM without text parsing.
      - chunks.jsonl stores one chunk dictionary per line (text + metadata).

    Critical contract:
      Row i of embeddings.npy MUST belong to line i of chunks.jsonl.
      Always write both files together in the same ingest run.
    """
    assert len(chunks) == embeddings.shape[0], "chunk count and vector rows must match"

    out_dir.mkdir(parents=True, exist_ok=True)
    emb_path = out_dir / "embeddings.npy"
    chunks_path = out_dir / "chunks.jsonl"

    np.save(emb_path, embeddings)

    with chunks_path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    return emb_path, chunks_path


# ===========================================================================
# EXPERIMENTS
# ===========================================================================
def experiment_a_batch_sizes(chunks, model):
    """A. Compare ingest speed across batch_size=1, 8, 32, 64 on a 128-chunk slice."""
    print("\n=== A. Batch size timing (first 128 chunks) ===")
    sample = chunks[:128]
    for bs in [1, 8, 32, 64]:
        t0 = time.perf_counter()
        embed_chunks(sample, model, batch_size=bs, show_progress_bar=False)
        elapsed = time.perf_counter() - t0
        print(f"  batch_size={bs:<2} -> {elapsed:.3f}s")


def experiment_b_binary_vs_json_size(embeddings, emb_path):
    """B. Compare raw binary .npy size vs storing the exact same vectors in JSON text."""
    print("\n=== B. Raw binary float32 (.npy) vs JSON text size ===")
    npy_bytes = emb_path.stat().st_size

    # Serialize only the vector lists as JSON text to measure exact byte cost.
    json_text = json.dumps(embeddings.tolist())
    json_bytes = len(json_text.encode("utf-8"))

    ratio = json_bytes / npy_bytes
    print(f"  embeddings.npy (float32 binary): {npy_bytes:>10,} bytes ({npy_bytes / 1024:.1f} KB)")
    print(f"  same vectors as JSON text:       {json_bytes:>10,} bytes ({json_bytes / 1024:.1f} KB)")
    print(f"  JSON / binary size ratio:        {ratio:.2f}x")


if __name__ == "__main__":
    docs = load_docs()
    chunks = chunk_all(docs, size=200, overlap=40)
    print(f"Loaded {len(docs)} documents -> {len(chunks)} chunks")

    model = SentenceTransformer(MODEL_NAME)
    embeddings = embed_chunks(chunks, model, batch_size=32)
    emb_path, chunks_path = save_index(chunks, embeddings)

    print(f"Saved {emb_path.name} ({embeddings.shape}, {embeddings.dtype}) and {chunks_path.name}")

    experiment_a_batch_sizes(chunks, model)
    experiment_b_binary_vs_json_size(embeddings, emb_path)

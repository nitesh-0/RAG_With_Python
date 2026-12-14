"""Day 1: Embeddings — the core pieces a RAG app needs."""

from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

DATA_DIR = Path(__file__).parent.parent / "data"

# Loads tokenizer + 6-layer encoder + mean pooling + normalize. Load once, reuse.
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
print("Embedding size:", model.get_embedding_dimension(), "| Max tokens:", model.max_seq_length)


def embed(texts):
    """Turn a list of texts into a NumPy array of shape (len(texts), 384).
    text -> tokens (cut at 256) -> 6 encoder layers -> mean pooling -> normalize.
    Row i = vector of texts[i], length 1, so row @ row = cosine similarity."""
    return model.encode(texts, normalize_embeddings=True)


def count_tokens(text):
    """Number of tokens incl. [CLS]/[SEP]. Tokenizer only, no model run.
    The 256 limit counts these tokens, so size chunks with this, not word count."""
    return len(model.tokenizer(text, verbose=False)["input_ids"])


# --- 1. Similarity matrix ---------------------------------------------------
sentences = [
    "Docker volumes keep data even after the container is removed.",
    "Data stored in a volume survives when you delete the container.",
    "Running alembic downgrade in production is safe.",
    "Running alembic downgrade in production is not safe.",
    "alembic upgrade head applies all migrations up to the latest revision.",
    "Multi-head attention runs several attention heads in parallel.",
    "How do I revert my most recent schema change?",
    "uv run alembic downgrade -1 undoes the last applied migration.",
    "I had pasta for dinner yesterday.",
]

vectors = embed(sentences)
# (9 x 384) @ (384 x 9) -> (9 x 9) cosine scores, every sentence vs every sentence.
similarity = vectors @ vectors.T

print("\nSimilarity matrix:")
for i, s in enumerate(sentences):
    print(f"  S{i}  {s}")
print("      " + "".join(f"S{j:<5}" for j in range(len(sentences))))
for i in range(len(sentences)):
    print(f"  S{i}  " + "".join(f"{similarity[i, j]:<6.2f}" for j in range(len(sentences))))


# --- 2. Top-k search: the heart of retrieval --------------------------------
def search(query, texts, text_vectors, k=3):
    """Return the k texts most similar to the query, as (score, text) pairs.
    Bi-encoder search: text vectors are precomputed, only the query is encoded."""
    query_vector = embed([query])[0]       # (384,)
    scores = text_vectors @ query_vector   # (N x 384) @ (384,) -> (N,) cosine scores
    print("\n scores of each sentence with query vector: ", scores)
    best = np.argsort(scores)[::-1][:k]    # indices of the k highest scores
    return [(float(scores[i]), texts[i]) for i in best]


query = "How do I undo my last migration?"
print(f"\nTop 3 for: {query!r}")
for score, text in search(query, sentences, vectors):
    print(f"  {score:.3f}  {text}")


# --- 3. Truncation check: text after 256 tokens is ignored ------------------
doc = (DATA_DIR / "Docker_Revision_Notes.md").read_text()
long_section = next(s for s in doc.split("\n## ") if count_tokens(s) > 300)
extra = "I had pasta for dinner yesterday."

a, b, c = embed([long_section, long_section + "\n\n" + extra, extra + "\n\n" + long_section])
print(f"\nSection has {count_tokens(long_section)} tokens (limit {model.max_seq_length})")
print(f"  same text + unrelated END:   {a @ b:.4f}   <- end was cut, vector unchanged")
print(f"  unrelated START + same text: {a @ c:.4f}   <- start is inside the limit, vector changes")

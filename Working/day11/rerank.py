"""Day 11: Cross-encoder reranker using cross-encoder/ms-marco-MiniLM-L-6-v2.

Unlike a bi-encoder, a cross-encoder reads [CLS] query [SEP] chunk [SEP]
together in one pass and outputs 1 unbounded relevance logit per pair.
"""

from sentence_transformers import CrossEncoder

RERANK_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"


# --- 1. Load cross-encoder model once and reuse -----------------------------
def load_reranker(model_name=RERANK_MODEL_NAME):
    """Load CrossEncoder (~90 MB, max_length=512 tokens for query + chunk)."""
    return CrossEncoder(model_name)


# --- 2. Rerank candidate hits from Stage 1 ----------------------------------
def rerank(query, hits, reranker, top_k=5):
    """Score every (query, chunk) pair jointly and return top_k (logit, chunk) pairs."""
    if not hits:
        return []

    pairs = [(query, chunk["text"]) for _score, chunk in hits]
    scores = reranker.predict(pairs)  # (len(hits),) raw relevance logits

    rescored = [(float(score), hits[i][1]) for i, score in enumerate(scores)]
    rescored.sort(key=lambda pair: pair[0], reverse=True)
    return rescored[:top_k]

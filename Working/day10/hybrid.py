"""Day 10: Hybrid retrieval — Reciprocal Rank Fusion (RRF) and weighted min-max.

Both functions take the top-pool_k (score, chunk) lists from Vector and BM25,
deduplicate by chunk["id"], assign one combined score, and return top-k hits.
"""


# --- 1. Reciprocal Rank Fusion (commented out — minmax_a0.5 won) ----------

# def rrf_fuse(vec_hits, bm25_hits, k_rrf=60, top_k=10):
#
#     scores = {}
#     chunk_by_id = {}
#
#     # Process Vector results and BM25 results
#     for hit_list in (vec_hits, bm25_hits):
#
#         # Start ranking from position 1
#         rank = 1
#
#         for result in hit_list:
#
#             chunk = result[1]
#             chunk_id = chunk["id"]
#
#             # Remember the actual chunk
#             chunk_by_id[chunk_id] = chunk
#
#             # Calculate this chunk's contribution to RRF score
#             contribution = 1 / (k_rrf + rank)
#
#             # Add contribution to its existing score
#             if chunk_id in scores:
#                 scores[chunk_id] += contribution
#             else:
#                 scores[chunk_id] = contribution
#
#             rank += 1
#
#     # Sort chunks by their combined RRF scores (highest first)
#     ranked = sorted(
#         scores.items(),
#         key=lambda item: item[1],
#         reverse=True
#     )
#
#     # Keep only the top_k results
#     ranked = ranked[:top_k]
#
#     # Build the final list of (score, chunk) tuples
#     results = []
#
#     for chunk_id, score in ranked:
#         chunk = chunk_by_id[chunk_id]
#         results.append((float(score), chunk))
#
#     return results


# --- 2. Weighted min-max normalization (score-based) ------------------------
def minmax_normalize(hits):
    """Rescale one retriever's raw scores into [0, 1] -> {chunk_id: norm_score}."""
    if not hits:
        return {}

    raw_scores = [score for score, _chunk in hits]
    s_min = min(raw_scores)
    s_max = max(raw_scores)
    span = s_max - s_min

    # Avoid division by zero when every candidate has the same score (e.g. all 0.0).
    if span == 0:
        return {chunk["id"]: 0.0 for _score, chunk in hits}

    return {chunk["id"]: (score - s_min) / span for score, chunk in hits}


def minmax_fuse(vec_hits, bm25_hits, alpha=0.5, top_k=10):
    """Merge two hit lists using alpha * vec_norm + (1 - alpha) * bm25_norm."""
    vec_norm = minmax_normalize(vec_hits)
    bm25_norm = minmax_normalize(bm25_hits)

    chunk_by_id = {}
    for _score, chunk in vec_hits:
        chunk_by_id[chunk["id"]] = chunk
    for _score, chunk in bm25_hits:
        chunk_by_id[chunk["id"]] = chunk

    scores = {}
    for cid in chunk_by_id:
        v = vec_norm.get(cid, 0.0)
        b = bm25_norm.get(cid, 0.0)
        scores[cid] = alpha * v + (1.0 - alpha) * b

    ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)[:top_k]
    return [(float(score), chunk_by_id[cid]) for cid, score in ranked]


# --- 3. Helper to wrap hybrid fusion into evaluate()'s search_fn contract ---
def make_hybrid_search(vec_fn, bm25_fn, fuse_fn, pool_k=30):
    """Return search(query, k) fetching pool_k from each retriever before fusing."""
    def search(query, k=5):
        vec_hits = vec_fn(query, pool_k)
        bm25_hits = bm25_fn(query, pool_k)
        return fuse_fn(vec_hits, bm25_hits, top_k=k)
    return search

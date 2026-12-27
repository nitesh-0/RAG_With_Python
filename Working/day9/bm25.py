"""Day 9: BM25 keyword search over chunks using rank_bm25.

Uses a code/CLI-aware regex tokenizer (not MiniLM WordPiece) so exact tokens
like 'session_revoked_suspicious', 'auto_error', '-v', and '-1' stay intact.
"""

import re
import sys
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

# Keep standalone CLI flags (-v, -1) and snake_case identifiers intact.
# Negative lookbehind (?<!\w) avoids turning 'non-deterministic' into '-deterministic'.
TOKEN_RE = re.compile(r"(?<!\w)-[a-z0-9]+\b|[a-z0-9_]+")


# --- 1. Tokenizer (must be identical at index time and query time) ----------
def tokenize(text):
    """Lowercase and split into whole words, identifiers, and standalone CLI flags."""
    return TOKEN_RE.findall(text.lower())


# --- 2. BM25 index wrapper --------------------------------------------------
class BM25Index:
    """Thin wrapper around BM25Okapi returning (score, chunk) pairs like vector search."""

    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks = chunks
        self.tokenized_corpus = [tokenize(c["text"]) for c in chunks]
        self.bm25 = BM25Okapi(self.tokenized_corpus, k1=k1, b=b)

    def search(self, query, k=10):
        """Return top-k (bm25_score, chunk) pairs sorted by descending score."""
        q_tokens = tokenize(query)
        scores = self.bm25.get_scores(q_tokens)  # (N,) unbounded BM25 scores
        best_indices = np.argsort(scores)[::-1][:k]

        results = []
        for idx in best_indices:
            results.append((float(scores[idx]), self.chunks[idx]))
        return results


if __name__ == "__main__":
    from day2.chunking import load_docs
    from day8.chunkers import chunk_heading_recursive_all

    docs = load_docs()
    chunks = chunk_heading_recursive_all(docs, max_tokens=200)
    index = BM25Index(chunks)

    print(f"Indexed {len(chunks)} chunks with BM25Okapi (k1=1.5, b=0.75)")
    for sample in [
        "When does the API return 401 SESSION_REVOKED_SUSPICIOUS or auto_error=False?",
        "What does docker compose down -v delete?",
        "How do I run alembic downgrade -1?",
    ]:
        print(f"\nQuery:  {sample}")
        print(f"Tokens: {tokenize(sample)}")
        for rank, (score, chunk) in enumerate(index.search(sample, k=3), start=1):
            print(f"  {rank}. {score:6.2f} | {chunk['id']} | {chunk['heading']}")

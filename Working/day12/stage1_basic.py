"""Day 12: ChromaDB vector storage and retrieval.

Run from the Working folder:
    HF_HUB_OFFLINE=1 uv run python day12/stage1_basic.py
"""

import sys
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import load_docs
from day3.ingest import embed_chunks
from day8.chunkers import chunk_heading_recursive_all

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DB_DIR = Path(__file__).resolve().parent / "chroma_db"

# 1. Prepare chunks and embeddings
docs = load_docs()
chunks = chunk_heading_recursive_all(docs, max_tokens=200)

model = SentenceTransformer(MODEL_NAME)
vectors = embed_chunks(chunks, model, batch_size=32)

print(f"Prepared {len(chunks)} chunks | vectors shape: {vectors.shape}")

# 2. Open persistent ChromaDB collection
client = chromadb.PersistentClient(path=str(DB_DIR))

collection = client.get_or_create_collection(
    name="rag_chunks",
    metadata={"hnsw:space": "cosine"},
)

# 3. Store chunk IDs, embeddings, text and metadata
collection.upsert(
    ids=[c["id"] for c in chunks],
    embeddings=vectors.tolist(),
    documents=[c["text"] for c in chunks],
    metadatas=[
        {
            "source": c["source"],
            "heading": c["heading"],
            "position": int(c["position"]),
        }
        for c in chunks
    ],
)

print(f"Stored chunks in ChromaDB: {collection.count()}")

# 4. Retrieve a stored record
sample_id = chunks[0]["id"]

rec = collection.get(
    ids=[sample_id],
    include=["documents", "metadatas", "embeddings"],
)

# 5. Embed query and retrieve top 5 matching chunks
query = "What does docker compose down -v delete?"

query_vec = model.encode(
    [query],
    normalize_embeddings=True,
)[0]

res = collection.query(
    query_embeddings=[query_vec.tolist()],
    n_results=5,
    include=["documents", "metadatas", "distances"],
)

# 6. Display top 5 search results
print(f"\nQuery: {query}")
print("\nTop 5 matched chunks:\n")

for rank, (cid, doc, meta, dist) in enumerate(
    zip(
        res["ids"][0],
        res["documents"][0],
        res["metadatas"][0],
        res["distances"][0],
    ),
    start=1,
):
    sim = 1.0 - float(dist)

    print(f"{rank}. Similarity: {sim:.4f} | ID: {cid}")
    print(f"   Source: {meta['source']}")
    print(f"   Heading: {meta['heading']}")
    print(f"   Text: {doc[:300]}")
    print()
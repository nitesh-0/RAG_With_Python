"""Day 5: FastAPI service — expose POST /ingest and POST /ask with stage timings.

Run from the Working folder:
    uv run uvicorn day5.api:app --reload

Open Swagger UI at: http://127.0.0.1:8000/docs
Full version with explanations and TestClient latency run: Learning/day5/api.py
"""

import sys
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Request, status
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import chunk_all, load_docs  # noqa: E402
from day3.ingest import embed_chunks, save_index  # noqa: E402
from day3.retrieve import INDEX_DIR, load_index  # noqa: E402
from day4.generate import (  # noqa: E402
    EMBED_MODEL_NAME,
    LLM_MODEL_NAME,
    SYSTEM_INSTRUCTION,
    build_prompt,
    extract_cited_sources,
    log_prompt,
    reorder_for_context,
)
 
LOG_PATH = Path(__file__).resolve().parent / "prompt_logs.jsonl"


# --- 1. Pydantic schemas ----------------------------------------------------
class AskRequest(BaseModel):
    model_config = {"extra": "forbid"}

    question: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=5, ge=1, le=20)


class SourceItem(BaseModel):
    rank: int
    id: str
    source: str
    heading: str
    score: float


class LatencyBreakdown(BaseModel):
    embed_ms: float
    search_ms: float
    llm_ms: float
    total_ms: float


class AskResponse(BaseModel):
    answer: str
    cited_sources: list[SourceItem]
    retrieved_sources: list[SourceItem]
    latency: LatencyBreakdown


class IngestResponse(BaseModel):
    documents: int
    chunks: int
    embedding_dim: int
    elapsed_ms: float


# --- 2. Startup / shutdown lifecycle ----------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Load MiniLM (~90 MB), Gemini client, and saved index once at startup.
    app.state.embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    app.state.client = genai.Client()
    app.state.ingest_lock = threading.Lock()

    emb_path = INDEX_DIR / "embeddings.npy"
    chunks_path = INDEX_DIR / "chunks.jsonl"
    if emb_path.exists() and chunks_path.exists():
        app.state.index = load_index(INDEX_DIR)
    else:
        app.state.index = None

    yield


app = FastAPI(
    lifespan=lifespan,
    title="RAG From Scratch API",
    version="0.1.0",
)


# --- 3. Routes --------------------------------------------------------------
@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "healthy"}


@app.post("/ingest", response_model=IngestResponse, tags=["RAG"])
def ingest(request: Request) -> IngestResponse:
    t0 = time.perf_counter()

    with request.app.state.ingest_lock:
        docs = load_docs()
        chunks = chunk_all(docs, size=200, overlap=40)
        embeddings = embed_chunks(chunks, request.app.state.embed_model, batch_size=32)
        save_index(chunks, embeddings, out_dir=INDEX_DIR)
        # Swap as one tuple so /ask never sees new embeddings with old chunks.
        request.app.state.index = (embeddings, chunks)

    elapsed_ms = (time.perf_counter() - t0) * 1000
    return IngestResponse(
        documents=len(docs),
        chunks=len(chunks),
        embedding_dim=int(embeddings.shape[1]),
        elapsed_ms=round(elapsed_ms, 2),
    )


@app.post("/ask", response_model=AskResponse, tags=["RAG"])
def ask(payload: AskRequest, request: Request) -> AskResponse:
    index = request.app.state.index
    if index is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Index not built yet. Call POST /ingest first.",
        )

    embeddings, chunks = index
    t_total_start = time.perf_counter()

    # Stage 1: embed query
    t0 = time.perf_counter()
    query_vec = request.app.state.embed_model.encode(
        [payload.question], normalize_embeddings=True
    )[0]
    query_vec = np.asarray(query_vec, dtype=np.float32)
    embed_ms = (time.perf_counter() - t0) * 1000

    # Stage 2: exact vector search
    t1 = time.perf_counter()
    scores = embeddings @ query_vec
    best_indices = np.argsort(scores)[::-1][: payload.k]
    hits = []
    for idx in best_indices:
        hits.append((float(scores[idx]), chunks[idx]))
    search_ms = (time.perf_counter() - t1) * 1000

    # Stage 3: reorder context, build prompt, and call Gemini
    ordered_hits = reorder_for_context(hits)
    prompt = build_prompt(payload.question, ordered_hits)

    t2 = time.perf_counter()
    response = request.app.state.client.models.generate_content(
        model=LLM_MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.0,
            max_output_tokens=512,
        ),
    )
    llm_ms = (time.perf_counter() - t2) * 1000
    total_ms = (time.perf_counter() - t_total_start) * 1000

    answer_text = (response.text or "").strip()
    cited_dicts = extract_cited_sources(answer_text, ordered_hits)

    retrieved_dicts = []
    for rank, (score, chunk) in enumerate(ordered_hits, start=1):
        retrieved_dicts.append({
            "rank": rank,
            "id": chunk["id"],
            "source": chunk["source"],
            "heading": chunk["heading"],
            "score": round(score, 4),
        })

    latency = LatencyBreakdown(
        embed_ms=round(embed_ms, 2),
        search_ms=round(search_ms, 2),
        llm_ms=round(llm_ms, 2),
        total_ms=round(total_ms, 2),
    )

    log_prompt(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "query": payload.question,
            "system_instruction": SYSTEM_INSTRUCTION,
            "prompt": prompt,
            "answer": answer_text,
            "cited_sources": cited_dicts,
            "retrieved": retrieved_dicts,
            "latency_ms": latency.model_dump(),
        },
        log_path=LOG_PATH,
    )

    return AskResponse(
        answer=answer_text,
        cited_sources=cited_dicts,
        retrieved_sources=retrieved_dicts,
        latency=latency,
    )


if __name__ == "__main__":
    uvicorn.run("day5.api:app", host="127.0.0.1", port=8000, reload=True)

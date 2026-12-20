"""Day 4: Generation — format retrieved chunks into a grounded prompt, call Gemini, and log every prompt.
Run from the Working folder: uv run python day4/generate.py
Full version with explanations and experiments: Learning/day4/generate.py"""

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from google.genai import types
from sentence_transformers import SentenceTransformer

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day3.retrieve import load_index, search  # noqa: E402

EMBED_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL_NAME = "gemini-3.5-flash-lite"
LOG_PATH = Path(__file__).resolve().parent / "prompt_logs.jsonl"

# Grounding rules stay in system_instruction, separate from retrieved text.
SYSTEM_INSTRUCTION = (
    "Answer the user's question using ONLY the context provided inside <context>. "
    "Do not use outside knowledge or guess missing facts. "
    "Cite the chunk number (for example [1] or [2]) next to statements taken from that chunk. "
    'If the context does not contain the answer, reply: "I don\'t know based on the provided notes."'
)


# --- 1. Order chunks and build the prompt -----------------------------------
def reorder_for_context(hits):
    """Put highest-scoring chunks at start and end, weakest in the middle."""
    front = []
    back = []
    for i, item in enumerate(hits):
        if i % 2 == 0:
            front.append(item)
        else:
            back.append(item)
    back.reverse()
    return front + back


def build_prompt(query, ordered_hits):
    """Format labeled chunks and question into one prompt string."""
    blocks = []
    for idx, (score, chunk) in enumerate(ordered_hits, start=1):
        heading = chunk["heading"]
        if not heading:
            heading = "-"
        header = f"[{idx}] source={chunk['source']} | heading={heading}"
        blocks.append(header + "\n" + chunk["text"])

    context_text = "\n---\n".join(blocks)
    return (
        "<context>\n"
        + context_text
        + "\n</context>\n\n"
        + f"Question: {query}"
    )


# --- 2. Resolve cited sources and log the full prompt -----------------------
def extract_cited_sources(answer_text, ordered_hits):
    """Map valid [N] or [N, M] tags in the answer back to Python's chunk metadata."""
    cited = []
    seen_ranks = []

    for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", answer_text):
        for part in group.split(","):
            rank = int(part.strip())
            if 1 <= rank <= len(ordered_hits) and rank not in seen_ranks:
                seen_ranks.append(rank)
                score, chunk = ordered_hits[rank - 1]
                cited.append({
                    "rank": rank,
                    "id": chunk["id"],
                    "source": chunk["source"],
                    "heading": chunk["heading"],
                    "score": score,
                })
    return cited


def log_prompt(entry, log_path=LOG_PATH):
    """Append one JSON record with the full prompt and response for debugging."""
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


# --- 3. Complete RAG answer pipeline ----------------------------------------
def answer(query, embed_model, embeddings, chunks, client, k=5, log_path=LOG_PATH):
    """Retrieve top-k chunks, call Gemini, and return answer + sources."""
    t0 = time.perf_counter()
    hits = search(query, embed_model, embeddings, chunks, k=k)
    retrieve_ms = (time.perf_counter() - t0) * 1000

    ordered_hits = reorder_for_context(hits)
    prompt = build_prompt(query, ordered_hits)

    t1 = time.perf_counter()
    response = client.models.generate_content(
        model=LLM_MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.0,  # deterministic output for factual Q&A
            max_output_tokens=512,
        ),
    )
    llm_ms = (time.perf_counter() - t1) * 1000

    answer_text = (response.text or "").strip()
    cited_sources = extract_cited_sources(answer_text, ordered_hits)

    retrieved = []
    for rank, (score, chunk) in enumerate(ordered_hits, start=1):
        retrieved.append({
            "rank": rank,
            "id": chunk["id"],
            "source": chunk["source"],
            "heading": chunk["heading"],
            "score": score,
        })

    log_prompt({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "query": query,
        "system_instruction": SYSTEM_INSTRUCTION,
        "prompt": prompt,
        "answer": answer_text,
        "cited_sources": cited_sources,
        "retrieved": retrieved,
        "latency_ms": {"retrieve": round(retrieve_ms, 2), "llm": round(llm_ms, 2)},
    }, log_path=log_path)

    return {
        "answer": answer_text,
        "cited_sources": cited_sources,
        "retrieved": retrieved,
        "latency_ms": {"retrieve": round(retrieve_ms, 2), "llm": round(llm_ms, 2)},
    }


if __name__ == "__main__":
    embeddings, chunks = load_index()
    embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    client = genai.Client()  # reads GEMINI_API_KEY from environment

    sample_queries = [
        "How do I undo my most recent database migration in Alembic?",
        "How do I keep Postgres data when a Docker container is deleted?",
        "Why do LLMs answer worse when important facts sit in the middle of a prompt?",
        "How do I configure a Kubernetes Ingress with TLS certificates?",
    ]

    for q in sample_queries:
        result = answer(q, embed_model, embeddings, chunks, client, k=5)
        print(f"\nQ: {q}")
        print(f"A: {result['answer']}")
        if result["cited_sources"]:
            print("Cited sources:")
            for s in result["cited_sources"]:
                print(f"  [{s['rank']}] {s['source']} | {s['heading']} ({s['id']})")
        else:
            print("Cited sources: none")
        print(f"Latency: retrieve={result['latency_ms']['retrieve']} ms | llm={result['latency_ms']['llm']} ms")

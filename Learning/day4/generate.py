"""
Day 4: Generation — Learning copy (read-only).

Longer explanations + experiments. The runnable version is Working/day4/generate.py.
Run from the Working folder:
    uv run python ../Learning/day4/generate.py

Parts:
    1. Chunk ordering for Lost in the Middle                   (concept 4)
    2. Prompt anatomy, delimiters, and grounding               (concepts 1, 2)
    3. Citation labeling + resolving [N] in Python             (concept 3)
    4. Gemini call (temperature=0) + full prompt logging       (concept 5)
    Experiments:
    A. Inspect the exact prompt text and chunk order ([R1..R5] vs [R1, R3, R5, R4, R2])
    B. Run in-scope, exact-flag, and out-of-scope queries and inspect cited vs retrieved
"""

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from google.genai import types
from sentence_transformers import SentenceTransformer

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
WORKING_DIR = ROOT_DIR / "Working"
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day3.retrieve import INDEX_DIR, load_index, search  # noqa: E402

EMBED_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL_NAME = "gemini-3.5-flash-lite"
LOG_PATH = WORKING_DIR / "day4" / "learning_prompt_logs.jsonl"

SYSTEM_INSTRUCTION = (
    "Answer the user's question using ONLY the context provided inside <context>. "
    "Do not use outside knowledge or guess missing facts. "
    "Cite the chunk number (for example [1] or [2]) next to statements taken from that chunk. "
    'If the context does not contain the answer, reply: "I don\'t know based on the provided notes."'
)


# ===========================================================================
# PART 1: Context ordering (concept 4)
# ===========================================================================
def reorder_for_context(hits):
    """Place highest-scoring chunks at the edges (start and end), weakest in middle.

    Example for 5 chunks sorted best-to-worst [R1, R2, R3, R4, R5]:
      even indices (0, 2, 4) -> front = [R1, R3, R5]
      odd indices  (1, 3)    -> back  = [R2, R4] -> reversed -> [R4, R2]
      result = [R1, R3, R5, R4, R2]
    R1 sits at the start, R2 sits right before the Question (recency), and
    R5 (weakest similarity score) sits in the middle.
    """
    front = []
    back = []
    for i, item in enumerate(hits):
        if i % 2 == 0:
            front.append(item)
        else:
            back.append(item)
    back.reverse()
    return front + back


# ===========================================================================
# PART 2: Prompt anatomy (concepts 1, 2)
# ===========================================================================
def build_prompt(query, ordered_hits):
    """Turn retrieved chunk dicts + query into one text prompt.

    gemini-3.5-flash-lite has no access to disk or embeddings.npy; only what
    we write into this string reaches the model. Clear --- dividers and
    <context> tags prevent chunk boundaries and headings from blurring together.
    """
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


# ===========================================================================
# PART 3: Resolving citations in Python (concept 3)
# ===========================================================================
def extract_cited_sources(answer_text, ordered_hits):
    """Map [N] tags returned by the LLM back to Python's exact chunk metadata.

    Keeping metadata in Python means:
      1. Displayed filenames come from chunk["source"], never LLM spelling.
      2. Out-of-range tags like [6] are ignored instead of crashing.
      3. On "I don't know", zero [N] tags appear -> cited_sources is [].
    """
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


# ===========================================================================
# PART 4: Prompt logging and Gemini generation (concept 5)
# ===========================================================================
def log_prompt(entry, log_path=LOG_PATH):
    """Save the complete prompt + retrieved metadata + raw reply for debugging."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def answer(query, embed_model, embeddings, chunks, client, k=5, order_mode="edges"):
    """Run retrieve -> order -> build prompt -> Gemini -> log -> return result."""
    t0 = time.perf_counter()
    hits = search(query, embed_model, embeddings, chunks, k=k)
    retrieve_ms = (time.perf_counter() - t0) * 1000

    if order_mode == "edges":
        ordered_hits = reorder_for_context(hits)
    else:
        ordered_hits = hits

    prompt = build_prompt(query, ordered_hits)

    t1 = time.perf_counter()
    response = client.models.generate_content(
        model=LLM_MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.0,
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
        "order_mode": order_mode,
        "system_instruction": SYSTEM_INSTRUCTION,
        "prompt": prompt,
        "answer": answer_text,
        "cited_sources": cited_sources,
        "retrieved": retrieved,
        "latency_ms": {"retrieve": round(retrieve_ms, 2), "llm": round(llm_ms, 2)},
    })

    return {
        "answer": answer_text,
        "cited_sources": cited_sources,
        "retrieved": retrieved,
        "prompt": prompt,
        "latency_ms": {"retrieve": round(retrieve_ms, 2), "llm": round(llm_ms, 2)},
    }


# ===========================================================================
# EXPERIMENTS
# ===========================================================================
def experiment_a_prompt_order(embed_model, embeddings, chunks):
    """A. Print how chunk ranks reorder before hitting the LLM."""
    print("\n=== A. Prompt chunk order: score order vs edge order ===")
    q = "How do I keep Postgres data when a Docker container is deleted?"
    hits = search(q, embed_model, embeddings, chunks, k=5)

    print("Score order (R1..R5):")
    for idx, (score, c) in enumerate(hits, start=1):
        print(f"  pos {idx}: score={score:.3f} | {c['id']}")

    reordered = reorder_for_context(hits)
    print("Edge order (R1, R3, R5, R4, R2):")
    for idx, (score, c) in enumerate(reordered, start=1):
        print(f"  pos {idx}: score={score:.3f} | {c['id']}")


def experiment_b_generation_cases(embed_model, embeddings, chunks, client):
    """B. Run real queries and inspect cited sources vs retrieved chunks."""
    print("\n=== B. Generation cases (in-scope, exact-flag, out-of-scope) ===")
    cases = [
        ("In-scope (Alembic)", "How do I undo my most recent database migration in Alembic?"),
        ("Exact-flag (-v)", "What does the -v flag do in docker compose down -v?"),
        ("Out-of-scope (K8s)", "How do I configure a Kubernetes Ingress with TLS certificates?"),
    ]

    for label, q in cases:
        res = answer(q, embed_model, embeddings, chunks, client, k=5)
        print(f"\n[{label}] {q}")
        print(f"  Answer: {res['answer']}")
        print(f"  Cited count: {len(res['cited_sources'])} | Retrieved count: {len(res['retrieved'])}")
        for s in res["cited_sources"]:
            print(f"    cited [{s['rank']}] {s['id']} ({s['score']:.3f})")
        print(f"  Latency: retrieve={res['latency_ms']['retrieve']} ms | llm={res['latency_ms']['llm']} ms")


if __name__ == "__main__":
    embeddings, chunks = load_index(INDEX_DIR)
    embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    client = genai.Client()

    experiment_a_prompt_order(embed_model, embeddings, chunks)
    experiment_b_generation_cases(embed_model, embeddings, chunks, client)
    print(f"\nFull prompts logged to: {LOG_PATH}")

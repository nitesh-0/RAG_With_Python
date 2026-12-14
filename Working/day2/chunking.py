"""Day 2: Loading and chunking — the core pieces a RAG app needs.
Full version with experiments and longer explanations: Learning/day2/chunking.py"""

import random
import re
import statistics
from pathlib import Path

from transformers import AutoTokenizer

DATA_DIR = Path(__file__).parent.parent / "data"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MAX_TOKENS = 256  # model limit, incl. [CLS] and [SEP]

# Same tokenizer that model.encode() uses, loaded alone (no model weights needed to chunk).
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)


# --- 1. Loading ------------------------------------------------------------
def clean(text):
    """Light cleaning: remove PDF-conversion noise, keep content and markdown structure."""
    text = text.replace("<br>", " ")               # line break inside table cells -> space
    text = re.sub(r"<sup>.*?</sup>", "", text)     # footnote / author markers
    return text


def load_docs(data_dir=DATA_DIR):
    """Read every .md file -> list of {"source": file name, "text": cleaned text}."""
    docs = []
    for path in sorted(data_dir.glob("*.md")):
        docs.append({"source": path.name, "text": clean(path.read_text(encoding="utf-8"))})
    return docs


# --- 2. Chunking -----------------------------------------------------------
def count_tokens(text):
    """Number of tokens incl. [CLS]/[SEP], exactly as model.encode() would see them."""
    return len(tokenizer(text, verbose=False)["input_ids"])


def heading_at(text, char_pos):
    """Last markdown heading at or before char_pos ("" if none)."""
    heading = ""
    for match in HEADING_RE.finditer(text):
        if match.start() > char_pos:
            break
        heading = match.group(1).strip("* ")
    return heading


def chunk_fixed(text, source, size=200, overlap=40):
    """Split one document into token windows -> list of chunk dicts.
    tokenize whole doc once (with char offsets) -> windows of `size` tokens,
    step = size - overlap -> chunk text = original text sliced by offsets.
    start_char / end_char refer to the CLEANED text.
    """
    assert 0 <= overlap < size <= MAX_TOKENS - 2, "need overlap < size <= 254"
    enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, verbose=False)
    offsets = enc["offset_mapping"]  # [(start_char, end_char), ...] one pair per token
    n = len(offsets)

    chunks, start, position = [], 0, 0
    while start < n:
        end = min(start + size, n)                     # window = tokens[start:end]
        start_char, end_char = offsets[start][0], offsets[end - 1][1]
        chunks.append({
            "id": f"{source}:{position}",
            "text": text[start_char:end_char],         # original text, never decode()
            "source": source,
            "position": position,
            "start_char": start_char,
            "end_char": end_char,
            "heading": heading_at(text, start_char),
            "n_tokens": end - start,                   # content tokens, no [CLS]/[SEP]
        })
        if end == n:                                   # window reached the end: stop
            break
        start += size - overlap
        position += 1
    return chunks


def chunk_all(docs, size=200, overlap=40):
    all_chunks = []

    for d in docs:
        chunks = chunk_fixed(
            d["text"],
            d["source"],
            size,
            overlap
        )

        for c in chunks:
            all_chunks.append(c)

    return all_chunks


# --- 3. Inspecting ---------------------------------------------------------
BAD_CHUNK_FLAGS = {
    "starts mid-sentence": lambda t: t[:1].islower(),
    "cuts a code block": lambda t: t.count("```") % 2 == 1,
    "table rows without header": lambda t: t.lstrip().startswith("|") and "---" not in t[:400],
    "ends with a heading": lambda t: bool(re.search(r"\n#{1,6} [^\n]*$", t.rstrip())),
}



def inspect(chunks):

    # 1. Get token counts
    sizes = []

    for c in chunks:
        sizes.append(c["n_tokens"])

    # 2. Find chunks exceeding the model limit
    over = []

    for c in chunks:
        if count_tokens(c["text"]) > MAX_TOKENS:
            over.append(c["id"])

    # 3. Print basic statistics
    print("Total chunks:", len(chunks))
    print("Minimum tokens:", min(sizes))
    print("Median tokens:", statistics.median(sizes))
    print("Maximum tokens:", max(sizes))

    print("Oversized chunks:", len(over), over[:5])

    # 4. Token-length distribution
    print("\nToken-length distribution:")

    for low in range(0, 200, 25):

        count = 0

        for s in sizes:
            if low < s <= low + 25:
                count += 1

        print(f"{low + 1}-{low + 25} | {count} | {'#' * (count // 10)}")

    # 5. Run quality checks
    print("\nQuality flags:")

    for name, check in BAD_CHUNK_FLAGS.items():

        flagged = []

        for c in chunks:
            if check(c["text"]):
                flagged.append(c)

        if flagged:
            print(name, ":", len(flagged), "Example:", flagged[0]["id"])
        else:
            print(name, ": 0")

    # 6. Print three random chunks
    print("\n3 random chunks to read:")

    random_chunks = random.Random(0).sample(chunks, 3)

    for c in random_chunks:
        print("\nChunk:", c["id"])
        print("Heading:", c["heading"])
        print("Tokens:", c["n_tokens"])
        print("Content:", c["text"])



if __name__ == "__main__":
    docs = load_docs()
    print(f"Loaded {len(docs)} documents")
    chunks = chunk_all(docs, size=200, overlap=40)
    inspect(chunks)

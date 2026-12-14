"""
Day 2: Loading and chunking — Learning copy (read-only).

Longer explanations + experiments. The runnable version is Working/day2/chunking.py.
(Originally run from the Working folder: uv run python day2/chunking.py)

Parts:
    1. Loading + light cleaning                (concept 1)
    2. Fixed-size token windows with offsets   (concepts 3, 4)
    3. Metadata per chunk                      (concept 5)
    4. Inspecting: stats + flags + reading     (concept 6)
    Experiments:
    A. What cleaning saves, per file
    B. decode() vs offsets on a real chunk
    C. Overlap: chunk counts + what neighbours share
    D. Chunk size sweep: counts and bad-chunk flags
    E. The "-v" table chunk and its missing header
    F. Boilerplate: how many chunks are reference lists
    G. Sanity checks every chunker should pass
"""

import random
import re
import statistics
from pathlib import Path

from transformers import AutoTokenizer

DATA_DIR = Path(__file__).parent.parent / "data"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MAX_TOKENS = 256  # model limit, counted WITH [CLS] and [SEP] -> 254 content tokens max

# This is the exact tokenizer model.encode() uses inside. We load it alone because
# chunking only needs to MEASURE and CUT; no model weights are needed for that.
# AutoTokenizer gives the "fast" (Rust) tokenizer, which is the one that can return
# character offsets (return_offsets_mapping=True). The older "slow" ones cannot.
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

# A markdown heading = a line starting with 1-6 '#' then a space.
# re.MULTILINE makes ^ and $ match at every line, not just the start/end of the file.
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)


# ===========================================================================
# PART 1: Loading (concept 1)
# ===========================================================================
def clean(text):
    """Light cleaning: remove pure formatting noise, keep content and structure.

    Your files are PDF -> markdown conversions, so they carry leftovers:
      - <br> inside table cells (~500 in total). Tokenized as  <  br  >  = 3 noise
        tokens each, which waste the 256 budget and dilute the averaged vector.
      - <sup>...</sup> author/footnote markers in the three research papers.
        "**Xin Qiu**<sup>* † 1</sup>" costs 20 tokens for a 2-word name.
    We do NOT strip '#', '|' or '```': headings, tables and code fences help the
    LLM read the chunk later, and they cost only a few tokens.
    Every cleaning rule is a guess about your data: a wrong one deletes content
    silently, so keep the rules few and obvious.
    """
    text = text.replace("<br>", " ")
    text = re.sub(r"<sup>.*?</sup>", "", text)  # .*? = shortest match, so one tag at a time
    return text


def load_docs(data_dir=DATA_DIR):
    """Read every .md file -> list of {"source": file name, "text": cleaned text}.

    `source` is recorded NOW: once the text is cut into chunks, nothing in a
    chunk's text tells you which file it came from.
    PDFs are ignored for now (PDF parsing is its own hard problem).
    """
    docs = []
    for path in sorted(data_dir.glob("*.md")):  # sorted -> same order every run
        docs.append({"source": path.name, "text": clean(path.read_text(encoding="utf-8"))})
    return docs


# ===========================================================================
# PART 2 + 3: Chunking with offsets, plus metadata (concepts 3, 4, 5)
# ===========================================================================
def count_tokens(text):
    """Tokens incl. [CLS]/[SEP] — exactly what model.encode() would see.

    Calling the tokenizer directly does NOT truncate, so a 463-token text gives
    463. verbose=False hides the "longer than 256 ... indexing errors" warning:
    we only count here, we never feed these IDs to the model.
    """
    return len(tokenizer(text, verbose=False)["input_ids"])


def heading_at(text, char_pos):
    """Last markdown heading at or before char_pos ("" if none).

    A 200-token window doesn't line up with sections: it may start mid-section or
    contain two headings. Rule: the chunk belongs to the section it STARTS in.
    Not perfect, but always defined and cheap. strip("* ") removes bold markers
    like "# **Attention Is All You Need**".
    """
    heading = ""
    for match in HEADING_RE.finditer(text):
        if match.start() > char_pos:
            break
        heading = match.group(1).strip("* ")
    return heading


def chunk_fixed(text, source, size=200, overlap=40):
    """Split ONE document into fixed token windows -> list of chunk dicts.

    Steps:
      1. Tokenize the whole document ONCE, without [CLS]/[SEP]
         (encode() adds those per chunk later, so content max = 254).
         return_offsets_mapping=True gives, for every token, its
         (start_char, end_char) in the ORIGINAL string, e.g.
             'ale'  -> (12, 15),  '##mb' -> (15, 17),  'mini' -> (62, 66) = 'MinI'
      2. Slide a window of `size` tokens; the next window starts
         `step = size - overlap` tokens later (200 - 40 = 160):
             chunk 0 = tokens 0..199, chunk 1 = 160..359, chunk 2 = 320..519 ...
         Guarantee: any text up to `overlap` tokens long is whole in some chunk.
      3. Chunk text = text[start of first token : end of last token].
         NEVER tokenizer.decode(ids): this tokenizer lowercases and adds spaces
         ("downgrade -1" -> "downgrade - 1") and loses newlines.
      4. Stop as soon as a window reaches the end, otherwise the last window
         could sit entirely inside the previous one (a pure duplicate).

    Metadata (concept 5), recorded now because it can't be recovered later:
      id         "source:position" — deterministic, so eval sets and logs keep
                 pointing at the same chunk on every re-ingest (same settings)
      source     citations (Day 4), filters (Day 12), re-ingest one file
      position   neighbours: merge adjacent hits, fetch surrounding context
      start_char / end_char   exact location (in the CLEANED text)
      heading    what the chunk is about; Day 8 will put it INTO the text
      n_tokens   limit check, stats, LLM budget (k x tokens)
    Metadata is stored BESIDE the vector: encode() only ever sees "text".
    """
    assert 0 <= overlap < size <= MAX_TOKENS - 2, "need overlap < size <= 254"
    enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, verbose=False)
    offsets = enc["offset_mapping"]
    n = len(offsets)

    chunks, start, position = [], 0, 0
    while start < n:                       # empty document -> no chunks
        end = min(start + size, n)         # last window may be shorter
        start_char, end_char = offsets[start][0], offsets[end - 1][1]
        chunks.append({
            "id": f"{source}:{position}",
            "text": text[start_char:end_char],
            "source": source,
            "position": position,
            "start_char": start_char,
            "end_char": end_char,
            "heading": heading_at(text, start_char),
            "n_tokens": end - start,
        })
        if end == n:
            break
        start += size - overlap
        position += 1
    return chunks


def chunk_all(docs, size=200, overlap=40):
    """Chunk each document SEPARATELY.

    If we joined all files into one long text first, a window could cover the end
    of the Docker notes and the start of the MinIO notes: half one topic, half
    another, with a wrong `source`.
    """
    return [c for d in docs for c in chunk_fixed(d["text"], d["source"], size, overlap)]


# ===========================================================================
# PART 4: Inspecting (concept 6)
# ===========================================================================
# Cheap heuristics. They only POINT your eyes at chunks worth reading.
BAD_CHUNK_FLAGS = {
    # first character lowercase -> the window began inside a sentence
    "starts mid-sentence": lambda t: t[:1].islower(),
    # odd number of ``` -> a code block was opened but not closed (or the reverse)
    "cuts a code block": lambda t: t.count("```") % 2 == 1,
    # starts with table rows but no |---| separator near the top -> header is elsewhere
    "table rows without header": lambda t: t.lstrip().startswith("|") and "---" not in t[:400],
    # last line is a heading -> the heading belongs to the NEXT chunk's content
    "ends with a heading": lambda t: bool(re.search(r"\n#{1,6} [^\n]*$", t.rstrip())),
}


def flag_counts(chunks):
    return {name: sum(check(c["text"]) for c in chunks) for name, check in BAD_CHUNK_FLAGS.items()}


def inspect(chunks):
    """Statistics check SIZE; reading checks QUALITY. You need both.

    In the concept-6 run, size stats were perfect while 75% of chunks started
    mid-sentence (that run used a broader "starts mid-sentence" heuristic, so its
    number was higher than this one's).
    """
    sizes = [c["n_tokens"] for c in chunks]
    # Re-count with [CLS]/[SEP] from the TEXT itself: catches any silent truncation.
    over = [c["id"] for c in chunks if count_tokens(c["text"]) > MAX_TOKENS]
    print(f"Chunks: {len(chunks)} | tokens min/median/max: "
          f"{min(sizes)}/{statistics.median(sizes)}/{max(sizes)}")
    print(f"Over {MAX_TOKENS} tokens (must be 0): {len(over)} {over[:5]}")

    print("\nToken-length distribution (almost all are full windows; the short ones are each file's tail):")
    for low in range(0, 200, 25):
        count = sum(low < s <= low + 25 for s in sizes)
        print(f"  {low + 1:>3}-{low + 25:<3} {count:>4} {'#' * (count // 10)}")

    print("\nQuality flags:")
    for name, check in BAD_CHUNK_FLAGS.items():
        flagged = [c for c in chunks if check(c["text"])]
        example = flagged[0]["id"] if flagged else "-"
        print(f"  {name:<28} {len(flagged):>4}   e.g. {example}")

    # Fixed seed -> the same 3 chunks every run, so you can compare runs.
    print("\n3 random chunks to read (ask: could the LLM answer something from this alone?):")
    for c in random.Random(0).sample(chunks, 3):
        print(f"\n--- {c['id']} | heading: {c['heading']!r} | {c['n_tokens']} tokens")
        print(c["text"])


# ===========================================================================
# EXPERIMENTS
# ===========================================================================
def experiment_a_cleaning():
    """A. Tokens saved by cleaning, per file."""
    print("\n=== A. What cleaning saves ===")
    for path in sorted(DATA_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        before, after = count_tokens(raw), count_tokens(clean(raw))
        if before != after:
            print(f"  {path.name:<55} {before:>6} -> {after:>6}  (-{before - after})")
    # Total for your notes: ~100,964 -> ~97,049 tokens (~3,900 noise tokens removed).


def experiment_b_decode_vs_offsets(chunks):
    """B. The same window, rebuilt two ways."""
    print("\n=== B. decode() vs offsets ===")
    c = next(c for c in chunks if "downgrade -1" in c["text"])
    ids = tokenizer(c["text"], add_special_tokens=False)["input_ids"]
    print("offsets:", c["text"][:150].replace("\n", "\\n"))
    print("decode: ", tokenizer.decode(ids)[:150])
    # decode: lowercased, "- 1", newlines gone. Offsets: your notes, exactly.


def experiment_c_overlap(docs):
    """C. Overlap: more chunks, and neighbours share text."""
    print("\n=== C. Overlap ===")
    for overlap in [0, 20, 40, 80]:
        print(f"  size 200, overlap {overlap:>2}: {len(chunk_all(docs, 200, overlap)):>4} chunks")
    # Your notes: 493 / 544 / 609 / 805 chunks  (roughly total_tokens / (size - overlap)).

    chunks = chunk_all(docs, 200, 40)
    a, b = chunks[0], chunks[1]  # neighbours in the same file
    shared = a["text"][b["start_char"] - a["start_char"]:]  # tail of a == head of b
    print(f"\n  {a['id']} and {b['id']} share ~40 tokens:\n  {shared!r}")
    # These shared tokens are why neighbours often BOTH land in top-k (Day 3+).


def experiment_d_size_sweep(docs):
    """D. Smaller chunks = more chunks; does that change the bad-chunk counts?"""
    print("\n=== D. Chunk size sweep (overlap = 20% of size) ===")
    for size in [100, 150, 200, 250]:
        chunks = chunk_all(docs, size, size // 5)
        print(f"  size {size:>3}: {len(chunks):>5} chunks | {flag_counts(chunks)}")
    # Fixed windows cut wherever they land, at every size: the flags don't go away
    # by changing size. That's what structure-aware splitting (Day 8) is for.


def experiment_e_v_flag_table(chunks):
    """E. The answer to the -v question, with its header in the previous chunk."""
    print("\n=== E. The 'compose down -v' table chunk ===")
    c = next(c for c in chunks if "compose down -v" in c["text"] and c["text"].lstrip().startswith("|"))
    prev = next(p for p in chunks if p["source"] == c["source"] and p["position"] == c["position"] - 1)
    print(f"  {c['id']} starts:\n{c['text'][:300]}")
    print(f"\n  its header row lives at the end of {prev['id']}:\n{prev['text'][-300:]}")


def experiment_f_boilerplate(chunks):
    """F. Chunks that answer no real question."""
    print("\n=== F. Boilerplate ===")
    refs = [c for c in chunks if c["heading"].lower().startswith("reference")]
    print(f"  {len(refs)} of {len(chunks)} chunks sit under a 'References' heading")
    # ~76 of ~609 (12%) for your notes: citation lists from the three papers.
    # They take index space and can win searches for paper titles/author names.
    # Options later: drop them at load time, or tag them in metadata and filter.


def experiment_g_sanity(docs, chunks):
    """G. Checks every chunker should pass."""
    print("\n=== G. Sanity checks ===")
    texts = {d["source"]: d["text"] for d in docs}
    assert all(c["text"] == texts[c["source"]][c["start_char"]:c["end_char"]] for c in chunks)
    print("  text == doc[start_char:end_char] for every chunk: OK")
    assert len({c["id"] for c in chunks}) == len(chunks)
    print("  all ids unique: OK")
    # Re-tokenizing the sliced text can differ by a token or two at the edges
    # (a cut inside a word re-tokenizes differently). This shows how often.
    diffs = [count_tokens(c["text"]) - 2 - c["n_tokens"] for c in chunks]
    print(f"  re-count vs n_tokens differs in {sum(d != 0 for d in diffs)} chunks "
          f"(max diff {max(map(abs, diffs))}) -> why we re-check the limit on the text")


if __name__ == "__main__":
    docs = load_docs()
    print(f"Loaded {len(docs)} documents")
    chunks = chunk_all(docs, size=200, overlap=40)
    inspect(chunks)

    experiment_a_cleaning()
    experiment_b_decode_vs_offsets(chunks)
    experiment_c_overlap(docs)
    experiment_d_size_sweep(docs)
    experiment_e_v_flag_table(chunks)
    experiment_f_boilerplate(chunks)
    experiment_g_sanity(docs, chunks)

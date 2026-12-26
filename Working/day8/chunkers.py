"""Day 8: Structure-aware markdown chunkers (Concepts 2 + 3).
Same chunk dict contract as Day 2 so every strategy runs through the same eval."""

import re
import sys
from pathlib import Path

WORKING_DIR = Path(__file__).resolve().parent.parent
if str(WORKING_DIR) not in sys.path:
    sys.path.insert(0, str(WORKING_DIR))

from day2.chunking import MAX_TOKENS, count_tokens, tokenizer  # noqa: E402

HEADING_LINE_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
SEPARATORS = ["\n\n", "\n", ". ", " "]


# --- 1. Markdown heading split (Concept 2) ----------------------------------
def split_by_headings(text):
    """Split markdown into sections at real headings (ignoring # inside code blocks).
    Returns list of {"heading", "heading_path", "text"} dicts.
    """
    sections = []
    heading_stack = []  # [(level, title), ...] for nested path like H1 > H2 > H3
    current_lines = []
    current_heading = ""
    current_path = ""
    in_code_block = False

    def flush():
        # Skip empty wrapper sections (heading line with no body text under it).
        body = "\n".join(current_lines).strip()
        if not body:
            return
        if current_lines and HEADING_LINE_RE.match(current_lines[0]) and len(current_lines) == 1:
            return
        sections.append({
            "heading": current_heading,
            "heading_path": current_path,
            "text": body,
        })

    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            current_lines.append(line)
            continue

        match = None if in_code_block else HEADING_LINE_RE.match(line)
        if match:
            flush()
            level = len(match.group(1))
            title = match.group(2).strip("* ")

            # Pop same-or-deeper headings so the stack reflects only current ancestors.
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))

            current_heading = title
            current_path = " > ".join(t for _lvl, t in heading_stack)
            current_lines = [line]
        else:
            current_lines.append(line)

    flush()
    return sections


# --- 2. Split a section into blocks while keeping code fences whole ---------
def split_into_blocks(text):
    """Split text on blank lines, except fenced code blocks stay as one block."""
    blocks = []
    lines = text.splitlines()
    current = []
    in_code_block = False

    for line in lines:
        if line.strip().startswith("```"):
            if not in_code_block:
                # Flush prose before the code block starts.
                prose = "\n".join(current).strip()
                if prose:
                    blocks.append(prose)
                current = [line]
                in_code_block = True
            else:
                # Closing fence finishes the whole code block as one atomic unit.
                current.append(line)
                blocks.append("\n".join(current).strip())
                current = []
                in_code_block = False
            continue

        if in_code_block:
            current.append(line)
        elif line.strip() == "":
            prose = "\n".join(current).strip()
            if prose:
                blocks.append(prose)
            current = []
        else:
            current.append(line)

    leftover = "\n".join(current).strip()
    if leftover:
        blocks.append(leftover)
    return blocks


# --- 3. Table splitting with header repeat (Concept 3) ----------------------
def is_markdown_table(block):
    """True when line 1 starts with '|' and line 2 is a separator row ('---')."""
    lines = block.splitlines()
    return (
        len(lines) >= 2
        and lines[0].lstrip().startswith("|")
        and "---" in lines[1]
    )


def split_table(block, max_tokens):
    """Split an oversized markdown table by row, repeating its 2-line header."""
    lines = block.splitlines()
    header = lines[0] + "\n" + lines[1]
    rows = lines[2:]

    chunks = []
    current_rows = []
    for row in rows:
        candidate = header + "\n" + "\n".join(current_rows + [row])
        if count_tokens(candidate) <= max_tokens:
            current_rows.append(row)
        else:
            if current_rows:
                chunks.append(header + "\n" + "\n".join(current_rows))
                current_rows = []
            # If a single row + header still exceeds max_tokens, fall back to splitting the row.
            single = header + "\n" + row
            if count_tokens(single) <= max_tokens:
                current_rows = [row]
            else:
                chunks.extend(split_by_tokens(single, max_tokens))

    if current_rows:
        chunks.append(header + "\n" + "\n".join(current_rows))
    return chunks


# --- 4. Recursive fallback splitter + greedy packer (Concept 3) -------------
def split_by_tokens(text, max_tokens):
    """Hard fallback: slice original text into token windows using char offsets."""
    limit = max_tokens - 2  # reserve [CLS] and [SEP]
    enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, verbose=False)
    offsets = enc["offset_mapping"]
    n = len(offsets)

    pieces = []
    start = 0
    while start < n:
        end = min(start + limit, n)
        pieces.append(text[offsets[start][0]:offsets[end - 1][1]])
        start = end
    return pieces


def recursive_split(text, max_tokens, separators=SEPARATORS):
    """Break text down only when it exceeds max_tokens: \n\n -> \n -> '. ' -> ' ' -> tokens."""
    if count_tokens(text) <= max_tokens:
        return [text]

    if not separators:
        return split_by_tokens(text, max_tokens)

    sep = separators[0]
    raw_parts = text.split(sep)

    # If this separator doesn't split the text, move straight to the next finer separator.
    if len(raw_parts) == 1:
        return recursive_split(text, max_tokens, separators[1:])

    pieces = []
    for part in raw_parts:
        part = part.strip()
        if not part:
            continue
        if count_tokens(part) <= max_tokens:
            pieces.append(part)
        else:
            pieces.extend(recursive_split(part, max_tokens, separators[1:]))

    return pack_pieces(pieces, max_tokens, sep)


def pack_pieces(pieces, max_tokens, sep="\n\n"):
    """Greedily merge consecutive small pieces while staying <= max_tokens."""
    packed = []
    current = ""
    for piece in pieces:
        if not piece:
            continue
        if not current:
            current = piece
            continue
        candidate = current + sep + piece
        if count_tokens(candidate) <= max_tokens:
            current = candidate
        else:
            packed.append(current)
            current = piece
    if current:
        packed.append(current)
    return packed


# --- 5. Combined heading + recursive chunker --------------------------------
def chunk_heading_recursive(text, source, max_tokens=200):
    """Split by markdown heading first, then split only oversized sections recursively.
    Every returned chunk fits inside max_tokens (incl. [CLS]/[SEP]) and MAX_TOKENS (256).
    """
    assert max_tokens <= MAX_TOKENS, f"max_tokens must be <= {MAX_TOKENS}"

    sections = split_by_headings(text)
    chunks = []
    position = 0

    for sec in sections:
        sec_text = sec["text"]

        # Fast path: whole section already fits in one chunk.
        if count_tokens(sec_text) <= max_tokens:
            sec_pieces = [sec_text]
        else:
            # Split into prose / table / atomic code blocks, then handle only oversized blocks.
            blocks = split_into_blocks(sec_text)
            atomic_pieces = []
            for block in blocks:
                if count_tokens(block) <= max_tokens:
                    atomic_pieces.append(block)
                elif is_markdown_table(block):
                    atomic_pieces.extend(split_table(block, max_tokens))
                else:
                    # Skip "\n\n" since split_into_blocks already separated blocks.
                    atomic_pieces.extend(recursive_split(block, max_tokens, SEPARATORS[1:]))
            sec_pieces = pack_pieces(atomic_pieces, max_tokens, sep="\n\n")

        for piece in sec_pieces:
            n_tok = count_tokens(piece)
            assert n_tok <= MAX_TOKENS, f"chunk exceeded {MAX_TOKENS} tokens ({n_tok}) in {source}"
            chunks.append({
                "id": f"{source}:{position}",
                "text": piece,
                "source": source,
                "position": position,
                "heading": sec["heading"],
                "heading_path": sec["heading_path"],
                "n_tokens": n_tok,
            })
            position += 1

    return chunks


def chunk_heading_recursive_all(docs, max_tokens=200):
    """Run chunk_heading_recursive over every loaded document."""
    all_chunks = []
    for doc in docs:
        all_chunks.extend(chunk_heading_recursive(doc["text"], doc["source"], max_tokens=max_tokens))
    return all_chunks

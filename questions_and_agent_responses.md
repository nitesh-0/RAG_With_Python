# Questions and Agent Responses

------------------------------------------------------------------------

## Question 1

go through the plan.md to understand what we are working on? CHAT.md to
understand where we are. and your memory for this project to understand
my learning style and other details. also, go through the existing code
and understand this as well. and then we will continue, for now just
understand it, no changes needed

## Agent Response 1

I've gone through the plan, the chat log, your memory and the code, and
changed nothing.

**What we're doing** - You're learning RAG from scratch in plain Python.
`Working/PLAN.md` lays out two weeks: - **Week 1:** build the whole
pipeline end to end, then break it on purpose. A real FastAPI service
comes on Day 5, the breaking happens on Days 6--7, and Day 7 also adds
an eval set with hit@k and MRR. - **Week 2:** improve retrieval with
chunking strategies, BM25, hybrid search with RRF, a reranker, Chroma,
and Gemini as a judge of the answers. Every change has to be backed by
an eval number. - After that come LangChain (only the parts that help),
LangGraph in depth, and a capstone project. - **Stack:** - Embeddings:
`all-MiniLM-L6-v2`, running locally on the CPU. It gives 384 numbers per
text and reads at most 256 tokens. - LLM: `gemini-3.5-flash-lite`. -
Data: the 12 `.md` files in `Working/data/`. We're ignoring the PDFs for
now. - Storage: NumPy now, then Chroma. - **Folders:** - `Working/` is
the runnable uv project. Each day's code there is short, with short,
exact comments. - `Learning/` holds read-only copies of the same `dayN/`
paths with the longer explanations and experiments. Nothing there gets
run. - Each day's revision PDF goes in `Working/dayN/`.

**How you learn (from memory)** - Each day goes in this order: list the
day's concepts → teach them one at a time → revision PDF → build. - For
each concept: I explain it, you ask your follow-up questions, then I
test you. You sometimes skip the test. - I explain from first principles
in plain words, with no analogies and no jargon-heavy summaries. Each
concept ends with a **Takeaway**. - I write the build code and you study
it. - You chose to keep this depth, and you'll stick to PLAN.md's
pacing. Each day's concepts stay within that day.

**Code so far** - `Working/day1/embeddings.py`: - `embed()` turns a list
of texts into a `(N, 384)` array of normalized vectors. -
`count_tokens()` counts the tokens the model sees. - It prints a 9×9
similarity matrix with the paraphrase, negation and same-keyword
pairs. - `search()` scores one query against all the texts with a single
matrix multiplication and keeps the top k. - A truncation demo shows
that text past 256 tokens is ignored. - `Working/day2/chunking.py`: -
`clean()` handles the `<br>` and `<sup>` noise. `load_docs()` reads
every file. - `chunk_fixed(text, source, size=200, overlap=40)` slides a
token window over each document. It uses offset mapping, so each chunk's
text is cut from the original text (never rebuilt with `decode()`). Each
chunk carries 8 metadata fields: id, source, position, start_char,
end_char, heading, n_tokens. - `chunk_all()` chunks each file
separately. - `inspect()` shows size statistics, checks that nothing is
over 256 tokens, plots the token-length distribution, counts 4 kinds of
bad chunks, and prints 3 random chunks to read. - The run code sits
under `__main__`, so Day 3 can import these functions without running
the checks. - Results: 609 chunks, none over the limit. 271 start
mid-sentence, and about 12% of the chunks are paper reference lists. -
The `Learning/day2/chunking.py` copy (318 lines) adds 7 experiments,
labelled A to G.

**Where we are** - Days 1 and 2 are done: concepts, revision PDFs and
code. - One Day 2 step is still open. You were to run
`day2/chunking.py`, read the 3 random chunks, and write the flag counts
plus 2--3 bad-chunk examples into `notes.md`. That file doesn't exist
yet. - **Next is Day 3, indexing and retrieval:** - Concepts:
brute-force search, why exact search is fine at your scale, and ANN/HNSW
at the idea level only. - Build: `ingest.py`, which saves
`embeddings.npy` and `chunks.jsonl`, plus `search(query, k)` and 20 real
questions.

Two small things I noticed: - `pyproject.toml` doesn't list
`transformers` directly, but it comes in with `sentence-transformers`. -
`Working/` has its own `.git` folder inside the outer repo.

Ready when you are. Say whether to finish `notes.md` first or start Day
3.

------------------------------------------------------------------------

## Question 2

great, currently we are in building part of day2. the code is written
but i don't understand it end to end. its feels complex to me and the
flow is not clear. so, what we will do next is to understand the code.
first tell me what are we doing in this code, high level. then what each
function in this code does, function level. then the complex part(line
of code) in each function and global. like what is HEADING_RE,what does
it do? HEADING_RE = re.compile(r"\^#{1,6}`\s`{=tex}+(.+?)`\s*`{=tex}\$",
re.MULTILINE), what is re.compile funciton? nothing about the
heading_at() function is clear, what does it do and what it returns?
what does this line do: assert 0 \<= overlap \< size \<= MAX_TOKENS -
2,"need overlap \< size \<= 254" enc = tokenizer(text,
add_special_tokens=False, return_offsets_mapping=True, verbose=False)
offsets = enc\["offset_mapping"\] \# \[(start_char, end_char), ...\] one
pair per token. n = len(offsets). nothing about the chunk_fixed()
function is clear. are we first chunking the all the docs in plain text
and then send to tokenizer or are we tokenizing the whole doc at once
and then chunk them according to tokens? what is c,d, docs in this line:
return \[c for d in docs for c in chunk_fixed(d\["text"\],
d\["source"\], size, overlap)\], nothing clear. inspect() is also not
clear. there are so many things unclear in this code, so explain all
these in a right flow/right order. follow my understanding/learning
style from your memory and CHAT.md file

## Agent Response 2

Your questions answer best in one order: the big picture, then what each
function does, then the hard lines one function at a time. I'll stop
after each part for your questions, the same way we did the concepts.

------------------------------------------------------------------------

# Part 1: What this file does, at a high level

The file has one job: **turn the 12 `.md` files into a list of small,
labeled pieces of text (chunks)**. On Day 3 each chunk becomes one
vector.

It does this in three stages, matching the three sections of the file:

    12 .md files on disk
       │
       │  1. LOAD     read each file, remove noise
       ▼
    docs = 12 dicts      {"source": "1_Overview.md", "text": "...4,885 characters..."}
       │
       │  2. CHUNK    cut each doc into windows of 200 tokens
       ▼
    chunks = 609 dicts   {"id": "1_Overview.md:0", "text": "...", "source": ..., "heading": ..., ...}
       │
       │  3. INSPECT  print numbers and samples so you can see whether the chunks are good
       ▼
    printout only (nothing is saved yet; Day 3 saves)

**Your main question: do we chunk the plain text first, or tokenize
first?**

We **tokenize the whole document once, and then cut by token count**.
The steps for one document:

1.  Give the whole text of `1_Overview.md` (4,885 characters) to the
    tokenizer. It returns **1,106 tokens**.
2.  For **each token**, the tokenizer also tells us **where it sits in
    the original text**: from character X to character Y.
3.  Take tokens 0--199 as the first window, then 160--359 as the second,
    and so on.
4.  For each window, look up the character position of its first and
    last token. Then **slice the original text** between those two
    positions.

So the counting happens in tokens, because the model's 256 limit is in
tokens. But **the text stored in each chunk is the original text**, cut
at token boundaries. That is the offsets idea from concept 3.

For `1_Overview.md` this gives 7 chunks:

    chunk 0: tokens   0–199  → characters    0–854
    chunk 1: tokens 160–359  → characters  666–1597   (40 tokens shared with chunk 0 = overlap)
    chunk 2: tokens 320–519  → characters 1402–2327
    ...

------------------------------------------------------------------------

# Part 2: What each function does

  -------------------------------------------------------------------------------------------------------
  \#                Name                                         Input → Output    One line
  ----------------- -------------------------------------------- ----------------- ----------------------
  1                 `clean(text)`                                string → string   Removes `<br>` and
                                                                                   `<sup>…</sup>` noise
                                                                                   left over from
                                                                                   converting the PDFs.

  2                 `load_docs()`                                nothing → list of Reads every `.md` file
                                                                 12 dicts          and returns
                                                                                   `{"source", "text"}`
                                                                                   for each.

  3                 `count_tokens(text)`                         string → int      Counts how many tokens
                                                                                   the model would see
                                                                                   for this text.

  4                 `heading_at(text, char_pos)`                 doc text, a       "Which section is this
                                                                 position → string position in?" It
                                                                                   returns the last
                                                                                   markdown heading that
                                                                                   appears **before**
                                                                                   that position.

  5                 `chunk_fixed(text, source, size, overlap)`   **one** doc →     The core of the file:
                                                                 list of chunk     tokenize once, slide
                                                                 dicts             windows, slice the
                                                                                   original text, attach
                                                                                   the metadata.

  6                 `chunk_all(docs, size, overlap)`             **all** docs →    Calls `chunk_fixed`
                                                                 one flat list of  for each doc and puts
                                                                 chunks            every result into one
                                                                                   list.

  7                 `inspect(chunks)`                            list of chunks →  Size statistics, the
                                                                 prints only       over-limit check, the
                                                                                   length histogram, the
                                                                                   bad-chunk flags, and 3
                                                                                   random chunks to read.
  -------------------------------------------------------------------------------------------------------

Globals: - `tokenizer` is MiniLM's tokenizer, loaded once. -
`HEADING_RE` is a pattern that finds markdown heading lines. Only
`heading_at` uses it. - `BAD_CHUNK_FLAGS` holds 4 small tests. Only
`inspect` uses them.

How they call each other:

    main
     ├─ load_docs() ──► clean()
     ├─ chunk_all() ──► chunk_fixed() ──► tokenizer(...)
     │                                └─► heading_at() ──► HEADING_RE
     └─ inspect()   ──► count_tokens(), BAD_CHUNK_FLAGS

**Takeaway:** the whole file is `load → chunk → inspect`. Only
`chunk_fixed` is hard. Everything else either prepares its input
(`load_docs`, `heading_at`) or checks its output (`inspect`).

------------------------------------------------------------------------

# Part 3: The hard lines, function by function (the plan)

I'll go in the order the data flows. Each step uses only things from the
steps before it:

1.  **`re`, `re.sub`, and `clean()` / `load_docs()`.** What a regular
    expression is, explained on the simple patterns first.
2.  **`HEADING_RE` and `heading_at()`.** `re.compile`, what each piece
    of `^#{1,6}\s+(.+?)\s*$` means, `re.MULTILINE`, and a walk-through
    on `1_Overview.md`. It shows why chunk 0's heading is `''`: the
    chunk starts at character 0, before the first `#` heading.
3.  **`chunk_fixed()`, line by line.** The `assert`, what
    `tokenizer(..., return_offsets_mapping=True)` returns, `offsets` and
    `n`, and the `while` loop traced with real numbers.
4.  **`chunk_all()`.** The `[c for d in docs for c in ...]` line
    rewritten as two plain `for` loops, so `c`, `d` and `docs` are
    clear.
5.  **`inspect()`.** Each print and each of the 4 flag lambdas.

Ask anything about Parts 1 and 2 first. Otherwise, say "next" and I'll
start with step 1, regex basics and loading.

------------------------------------------------------------------------

## Question 3

i still couldn't visualize the flow. what goes to each function, what
does it do with it, what comes out, and in what order this functions
calling flow. like to every function do the whole text of a file without
chunking flows or chunk flows? let's learn the flow with an example.
take a document say overview.md, then explain how it flow through
everything. not needed all the content, just say in words, tokens count.
the important part is that where goes the whole doc text, where goes
chunk text, what does position mean here, the heading_at funciton is
still not clear. you can also create a block diagram with flow to
explain and visualize it better.

## Agent Response 3

Below I follow one real file, `1_Overview.md`, through the whole code.
Every number comes from running the code on it.

------------------------------------------------------------------------

# The whole flow in one diagram

                             ┌──────────────────────────────┐
      data/ folder           │ 12 .md files on disk         │
                             └──────────────┬───────────────┘
                                            │
     ═══════════ STAGE 1: LOAD  (works on WHOLE file texts) ═══════════
                                            ▼
                             ┌──────────────────────────────┐
                             │ load_docs()                  │
                             │   for each file:             │
                             │     read whole file  ──►  clean(whole text)
                             └──────────────┬───────────────┘
                                            ▼
       docs = [ {"source": "1_Overview.md",     "text": WHOLE text, 4,885 chars},
                {"source": "2_Attention_...md", "text": WHOLE text, 6,081 chars},
                ... 12 dicts ... ]

     ═══════════ STAGE 2: CHUNK  (WHOLE text goes in, CHUNKS come out) ═══════════
                                            ▼
                             ┌──────────────────────────────┐
                             │ chunk_all(docs)              │
                             │   for each doc:              │
                             │     chunk_fixed(doc's WHOLE text, doc's name)
                             └──────────────┬───────────────┘
                                            ▼
                  ┌──────────────────────────────────────────────────┐
                  │ chunk_fixed("…4,885 chars…", "1_Overview.md")    │
                  │                                                  │
                  │  a) tokenizer(WHOLE text) → 1,106 tokens,        │
                  │     each with its (start_char, end_char)         │
                  │  b) cut tokens into windows of 200               │
                  │  c) for each window:                             │
                  │       slice the WHOLE text → chunk text          │
                  │       heading_at(WHOLE text, chunk's start_char) │
                  │       build one chunk dict                       │
                  └──────────────────────┬───────────────────────────┘
                                         ▼
                           7 chunk dicts for 1_Overview.md
                                         │
             chunk_all collects them from all 12 files into ONE list
                                         ▼
       chunks = [ 609 chunk dicts ]   (7 from 1_Overview.md + the chunks of the other 11 files)

     ═══════════ STAGE 3: INSPECT  (works only on CHUNKS) ═══════════
                                         ▼
                             ┌──────────────────────────────┐
                             │ inspect(chunks)              │
                             │   count_tokens(chunk text)   │
                             │   flag tests on chunk text   │
                             │   print 3 random chunks      │
                             └──────────────────────────────┘
                                         ▼
                                  printout only

**What each function gets, whole text or a chunk:**

  ------------------------------------------------------------------------------
  Function                       Gets                    Gives back
  ------------------------------ ----------------------- -----------------------
  `load_docs()`                  nothing (it reads the   12 dicts, each holding
                                 folder itself)          a **whole** file text

  `clean(text)`                  **one whole** file text the same whole text,
                                                         with the noise removed

  `chunk_all(docs)`              all 12 docs             one flat list of 609
                                                         chunks

  `chunk_fixed(text, source)`    **one whole** file text the chunks of that one
                                 plus its file name      file (7 for Overview)

  `heading_at(text, char_pos)`   **one whole** file text one heading string
                                 plus a single number    

  `inspect(chunks)`              the 609 **chunks**      prints only

  `count_tokens(text)`           **one chunk's** text    one number
                                 (inside `inspect`)      
  ------------------------------------------------------------------------------

The whole text and the chunks meet in **one place only**: `chunk_fixed`.
It takes the whole text in and sends chunks out. Before it, everything
handles whole texts. After it, everything handles chunks.

------------------------------------------------------------------------

# Following `1_Overview.md` step by step

### Step 1: `load_docs()` → `clean()`

-   It reads the file, which is about 4,900 characters.
-   `clean()` removes `<br>` and `<sup>` noise. Very little of it is in
    this file, and 4,885 characters remain.
-   Output:
    `{"source": "1_Overview.md", "text": <the whole 4,885 characters>}`

Nothing is cut yet. This is still the whole file.

### Step 2: `chunk_all()` hands this one doc to `chunk_fixed()`

`chunk_fixed(<whole 4,885 characters>, "1_Overview.md", size=200, overlap=40)`

**2a. Tokenize the whole text once.** The result is 1,106 tokens. Along
with them, the tokenizer returns a list that says, for each token, where
it sits in the text:

    token 0    "1"    → characters (0, 1)
    token 1    "."    → characters (1, 2)
    token 2    "overview" → characters (3, 11)
    ...
    token 1105 ...    → characters (…, 4882)

This list is called `offsets`. It is the bridge between token numbers
and character positions.

**2b. Slide the windows.** Each window is 200 tokens long. The next
window starts 200 − 40 = 160 tokens later.

    window 0: tokens    0 – 199
    window 1: tokens  160 – 359
    window 2: tokens  320 – 519
    window 3: tokens  480 – 679
    window 4: tokens  640 – 839
    window 5: tokens  800 – 999
    window 6: tokens  960 – 1105   ← only 146 tokens left; the end of the file is reached, stop

**2c. Turn each token window into a piece of the original text.** Take
the first token's start character and the last token's end character,
then slice the whole text between them:

    window 0: token 0 starts at char 0,   token 199 ends at char 854   → text[0:854]
    window 1: token 160 starts at char 666, token 359 ends at char 1597 → text[666:1597]
    ...

The result for `1_Overview.md`, all 7 chunks:

  -------------------------------------------------------------------------------
  id                  position       tokens         start_char →   heading
                                                    end_char       
  ------------------- -------------- -------------- -------------- --------------
  `1_Overview.md:0`   0              200            0 → 854        `''` (empty)

  `1_Overview.md:1`   1              200            666 → 1597     Why LLMs Get
                                                                   Worse as
                                                                   Context Gets
                                                                   Longer

  `1_Overview.md:2`   2              200            1402 → 2327    1\. Truncation

  `1_Overview.md:3`   3              200            2160 → 3000    2\. Attention
                                                                   degradation

  `1_Overview.md:4`   4              200            2809 → 3667    4\. Context
                                                                   dilution

  `1_Overview.md:5`   5              200            3486 → 4435    Side by side

  `1_Overview.md:6`   6              146            4231 → 4882    What to do
                                                                   about it
  -------------------------------------------------------------------------------

Look at chunk 1. It starts at character 666, which comes before chunk 0
ends at 854. Characters 666--854 appear in both chunks. That shared
region is the 40-token overlap, seen in characters.

### Step 3: the other 11 files go through the same Step 2, one at a time. `chunk_all` puts all of their chunks into one list of 609.

### Step 4: `inspect(chunks)` sees only those 609 chunks. It never sees a whole file again.

------------------------------------------------------------------------

# What `position` means

`position` is the **chunk's number inside its own file**: 0 for the
first chunk, 1 for the second, and so on. It restarts at 0 for every
file.

-   `1_Overview.md` has positions 0--6.
-   `2_Attention_degradation.md` starts again at 0.

`id` is just the file name and the position joined together:
`"1_Overview.md:3"` means "the 4th chunk of 1_Overview.md". That gives
every chunk a unique name across all 609.

It's useful because when search returns chunk 3, you know its neighbours
are chunks 2 and 4 of the same file. Later you can fetch them for more
context, or show them while debugging.

------------------------------------------------------------------------

# `heading_at()`, with this example

**The question it answers:** "This chunk starts at character X of the
file. Which section of the file is that?"

**What it gets:** the **whole** file text plus one number, the chunk's
`start_char`. **What it returns:** one string, the title of the last
heading that appears **at or before** that character. If no heading
comes before it, it returns `''`.

**How it works:** 1. `HEADING_RE` finds every heading line in the whole
text (lines starting with `#`, `##`, `###` and so on) and gives each
one's **character position**. For `1_Overview.md` they are:
`char   14   Why LLMs Get Worse as Context Gets Longer    char 1255   The four problems    char 1278   1. Truncation    char 1831   2. Attention degradation    char 2295   3. Lost in the middle    char 2794   4. Context dilution    char 3294   Side by side    char 3884   What to do about it    char 4348   Closing`
2. It walks down that list from the top and keeps the latest heading it
has passed. It **stops as soon as a heading lies after** the chunk's
start.

**Traced for three chunks:**

-   **Chunk 0, start_char = 0.** The first heading is at char 14, which
    is already after 0, so it stops immediately with nothing kept →
    `''`. Chunk 0 begins with the line "1. Overview", which is plain
    text and not a `#` heading. The first real heading comes 14
    characters later.

-   **Chunk 3, start_char = 2160.**

        14   ≤ 2160 → keep "Why LLMs…"
        1255 ≤ 2160 → keep "The four problems"
        1278 ≤ 2160 → keep "1. Truncation"
        1831 ≤ 2160 → keep "2. Attention degradation"
        2295 > 2160 → STOP

    → `"2. Attention degradation"`

-   **Chunk 4, start_char = 2809.** The last heading at or before 2809
    is "4. Context dilution" at char 2794. The chunk starts 15
    characters into that heading line, which is why its text begins with
    "dilution ...". The heading is still correct.

**One thing to notice:** chunk 3 runs from 2160 to 3000. It **also
contains** "3. Lost in the middle" (at 2295) and part of "4. Context
dilution" (at 2794). Its `heading` field only says "2. Attention
degradation", because `heading_at` reports the section the chunk
**starts in**, not every section inside it. That is a limit of
fixed-size windows: one chunk can span 2--3 sections. Day 8's
heading-based chunking fixes this.

**Why we store the heading at all:** on Day 4 the LLM can cite
"1_Overview.md › 2. Attention degradation" instead of just a file name.
On Day 8, the heading text can be added to the start of the chunk so the
embedding knows the topic.

------------------------------------------------------------------------

**Takeaway:** whole file texts flow only up to `chunk_fixed`. Inside it,
the text is tokenized **once**, cut by token counts, and turned back
into **original text slices** through `offsets`. From then on,
everything (search on Day 3, the LLM on Day 4) works only with chunk
dicts. `position` is "which chunk of this file", and `heading` is "which
section this chunk starts in".

Ask anything about this flow. When it feels clear, say "next" and I'll
go line by line, starting with the regex in `HEADING_RE` and then the
inside of `chunk_fixed` (the `assert`, the tokenizer call and the
`while` loop).

------------------------------------------------------------------------

## Question 4

great, this explanation clarified the flow better, do use such way where
it fits for explanation of build(code) part. now, move onto part3:
explain all these:

`<pasted_content id="95be">`{=html} Part 3: The hard lines, function by
function (the plan)

I'll go in the order the data flows. Each step uses only things from the
steps before it:

1.  re, re.sub, and clean() / load_docs(). What a regular expression is,
    explained on the simple patterns first.
2.  HEADING_RE and heading_at(). re.compile, what each piece of
    \^#{1,6}`\s`{=tex}+(.+?)`\s*`{=tex}\$ means, re.MULTILINE, and a
    walk-through on 1_Overview.md. It shows why chunk 0's heading is '':
    the chunk starts at character 0, before the first \# heading.
3.  chunk_fixed(), line by line. The assert, what tokenizer(...,
    return_offsets_mapping=True) returns, offsets and n, and the while
    loop traced with real numbers.
4.  chunk_all(). The \[c for d in docs for c in ...\] line rewritten as
    two plain for loops, so c, d and docs are clear.
5.  inspect(). Each print and each of the 4 flag lambdas.
    `</pasted_content id="95be">`{=html}

## Agent Response 4

I saved your preference: when I explain build code, I'll use a block
diagram and trace one real file through it with real numbers.

I'll take Part 3 in two pieces. Steps 1 and 2 are both about **regular
expressions**, so they belong together and I cover them here. Steps 3--5
(`chunk_fixed`, `chunk_all` and `inspect`) are about tokens and loops,
so they come next. That keeps this to one concept.

------------------------------------------------------------------------

# Step 1: Regular expressions, `clean()` and `load_docs()`

## What a regular expression is

A regular expression (regex) is a **pattern that describes what some
text looks like**, instead of the exact text. Python's `re` module uses
such patterns to **find** text or **replace** it.

-   Exact text: `"<br>"` matches only those 4 characters.
-   A pattern: `<sup>.*?</sup>` means "`<sup>`, then any characters,
    then `</sup>`". It matches `<sup>_∗_</sup>` and also
    `<sup>* † 1</sup>`.

When the text you're looking for is always the same, you don't need
regex. When it varies, you do.

## `clean()`, line by line

``` python
def clean(text):
    text = text.replace("<br>", " ")
    text = re.sub(r"<sup>.*?</sup>", "", text)
    return text
```

**Input:** one **whole** file text. **Output:** the same whole text with
the noise removed.

**Line 1: `text.replace("<br>", " ")`.** This is a plain string replace,
with no regex involved. `<br>` is always exactly the same 4 characters.

Where `<br>` came from: a markdown table cell can't hold a newline. When
the PDFs were converted to markdown, line breaks inside table cells
became `<br>`. A real line from
`DB_Migrations_Alembic_Revision_Notes.md`:

    before: …settings like the DB connection<br>URL (often overridden in…
    after:  …settings like the DB connection URL (often overridden in…

Without this line, the tokenizer turns each `<br>` into 3 tokens (`<`,
`br`, `>`). Those tokens carry no meaning and take up space in the
256-token budget. Your files contain about 110 of them.

**Line 2: `re.sub(r"<sup>.*?</sup>", "", text)`.**
`re.sub(pattern, replacement, text)` means "find every piece of `text`
that fits `pattern` and replace it with `replacement`". The replacement
here is `""`, so the matches are deleted.

The pattern, piece by piece:

  -----------------------------------------------------------------------
  Piece                               Meaning
  ----------------------------------- -----------------------------------
  `<sup>`                             these exact 5 characters

  `.`                                 any **one** character (except a
                                      newline)

  `*`                                 the thing before it (`.`), repeated
                                      0 or more times

  `?`                                 after `*`, it means "as **few** as
                                      possible", so stop at the **first**
                                      `</sup>`

  `</sup>`                            these exact 6 characters
  -----------------------------------------------------------------------

Why the `?` matters, on a real line from `attention.md`:

    **Noam Shazeer**<sup>_∗_</sup> **Niki Parmar**<sup>_∗_</sup>

-   With `.*?` (as few as possible), each `<sup>…</sup>` is removed
    separately: `**Noam Shazeer** **Niki Parmar**` ✅
-   With `.*` (as many as possible), the match runs from the first
    `<sup>` to the **last** `</sup>` and deletes everything between
    them: `**Noam Shazeer**` ❌ (Niki Parmar's name is gone)

**`r"..."` (the `r` before the string)** makes it a raw string:
backslashes are kept exactly as typed. This pattern has no backslashes,
but `HEADING_RE` does (`\s`), and there it matters. It's a habit to
always write regex patterns as `r"..."`.

## `load_docs()`, line by line

``` python
DATA_DIR = Path(__file__).parent.parent / "data"

def load_docs(data_dir=DATA_DIR):
    docs = []
    for path in sorted(data_dir.glob("*.md")):
        docs.append({"source": path.name, "text": clean(path.read_text(encoding="utf-8"))})
    return docs
```

**`DATA_DIR`** works out where the data folder is, starting from where
this code file sits:

    __file__                 Working/day2/chunking.py
    .parent                  Working/day2
    .parent                  Working
    / "data"                 Working/data

So the code finds `data/` no matter which folder you run it from.

**`data_dir=DATA_DIR`** is a default argument. `load_docs()` uses
`Working/data`, and `load_docs(some_other_path)` would use another
folder.

**`data_dir.glob("*.md")`** lists every file in that folder whose name
ends in `.md`. The PDFs are skipped.

**`sorted(...)`** puts the files in alphabetical order. `glob` has no
fixed order, so without this a run could print a different order each
time.

**`path.read_text(encoding="utf-8")`** reads the whole file into one
string.

**`path.name`** is just the file name, like `"1_Overview.md"`, without
the folder.

Flow for one file:

    Working/data/1_Overview.md
       │ read_text()           → whole text, ~4,900 chars
       │ clean()               → whole text, 4,885 chars
       ▼
    {"source": "1_Overview.md", "text": <whole cleaned text>}   → appended to docs

After the loop, `docs` holds 12 such dicts.

------------------------------------------------------------------------

# Step 2: `HEADING_RE` and `heading_at()`

## `HEADING_RE`, piece by piece

``` python
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)
```

A markdown heading is a line that starts with 1 to 6 `#` characters,
then a space, then the title. The pattern describes exactly that:

  -----------------------------------------------------------------------
  Piece                               Meaning
  ----------------------------------- -----------------------------------
  `^`                                 the start of a line

  `#{1,6}`                            the `#` character, 1 to 6 times
                                      (`#`, `##` ... `######`)

  `\s+`                               one or more spaces or tabs (`\s` =
                                      any whitespace character)

  `(.+?)`                             **the title.** One or more of any
                                      character, as few as possible. The
                                      `( )` **captures** it so we can
                                      read it out later.

  `\s*`                               zero or more trailing spaces

  `$`                                 the end of the line
  -----------------------------------------------------------------------

Matched against a real line from `1_Overview.md` (it really does end
with a space):

    # Why LLMs Get Worse as Context Gets Longer␣
    ^ │└─────────────── (.+?) ────────────────┘│$
      #{1,6} = "#"                             \s* = "␣"
       \s+ = " "

→ the captured title is `"Why LLMs Get Worse as Context Gets Longer"`,
without the trailing space.

**Why `(.+?)` and not `(.+)`?** With `.+` (as many as possible), the
title would take the trailing space too, because `\s*` is allowed to
match nothing. With `.+?`, the title gives up characters as soon as the
rest of the pattern (`\s*$`) can match. So the trailing spaces go to
`\s*` and the title comes out clean.

**What doesn't match:** the first line of `1_Overview.md` is
`1. Overview`. It has no `#`, so it is plain text. That's why chunk 0's
heading is `''`.

## `re.MULTILINE`

By default, `^` means "the start of the **whole text**" and `$` means
"the end of the **whole text**". Then the pattern could only match if
the entire 4,885-character file were one heading line, so it would find
nothing.

`re.MULTILINE` changes that: `^` and `$` mean the start and end of
**each line**. Now every line of the file is tested.

## `re.compile`

`re.compile(pattern, flags)` turns the pattern string into a **pattern
object** once and stores it in `HEADING_RE`. You can then call it
directly: `HEADING_RE.finditer(text)`.

Why do it: `heading_at` runs once per chunk, 609 times. Compiling once
gives the pattern a **name** and keeps the pattern and its flag together
in one place. Python also caches recently used patterns by itself, so
the speed gain is small. The main gain is clarity.

## `finditer` and what a match gives you

`HEADING_RE.finditer(whole_text)` goes down the text from top to bottom
and gives back **one match object per heading**. From each match you
use:

  -----------------------------------------------------------------------------------------------
  Call                    Gives                   Example
  ----------------------- ----------------------- -----------------------------------------------
  `match.start()`         the character position  `14`
                          where the match begins  
                          (at the `#`)            

  `match.group(1)`        the text captured by    `"Why LLMs Get Worse as Context Gets Longer"`
                          `( )`, the title        
  -----------------------------------------------------------------------------------------------

For `1_Overview.md`, `finditer` gives these 9 matches:

    start()   group(1)
      14      Why LLMs Get Worse as Context Gets Longer
    1255      The four problems
    1278      1. Truncation
    1831      2. Attention degradation
    2295      3. Lost in the middle
    2794      4. Context dilution
    3294      Side by side
    3884      What to do about it
    4348      Closing

## `heading_at()`, line by line

``` python
def heading_at(text, char_pos):
    heading = ""
    for match in HEADING_RE.finditer(text):
        if match.start() > char_pos:
            break
        heading = match.group(1).strip("* ")
    return heading
```

**Input:** the **whole** file text plus one number (a chunk's
`start_char`). **Output:** one title string.

  ----------------------------------------------------------------------------
  Line                                     What it does
  ---------------------------------------- -----------------------------------
  `heading = ""`                           Start with "no heading yet". If no
                                           heading comes before `char_pos`,
                                           this is what's returned.

  `for match in …finditer(text)`           Visit the headings from the top of
                                           the file down.

  `if match.start() > char_pos: break`     This heading lies **after** the
                                           chunk's start, so it and every
                                           heading below it are too late.
                                           Stop.

  `heading = match.group(1).strip("* ")`   This heading is at or before the
                                           chunk start, so remember it. Each
                                           later heading overwrites it, so in
                                           the end you hold the **last** one
                                           before `char_pos`.

  `return heading`                         
  ----------------------------------------------------------------------------

**`.strip("* ")`** removes any `*` and space characters from **both
ends**. It treats `"* "` as a set of characters to remove, not as one
string. A real heading from the Alembic notes is in bold:

    ### **Step 2 — add the new model + foreign key:**
    group(1)     → "**Step 2 — add the new model + foreign key:**"
    .strip("* ") → "Step 2 — add the new model + foreign key:"

**Traced for chunk 3 of `1_Overview.md`** (`start_char = 2160`):

    match at   14 → 14   > 2160? no  → heading = "Why LLMs Get Worse as Context Gets Longer"
    match at 1255 → 1255 > 2160? no  → heading = "The four problems"
    match at 1278 → 1278 > 2160? no  → heading = "1. Truncation"
    match at 1831 → 1831 > 2160? no  → heading = "2. Attention degradation"
    match at 2295 → 2295 > 2160? YES → break
    return "2. Attention degradation"

**Chunk 0** (`start_char = 0`): the first match is at 14, and 14 \> 0,
so it breaks immediately. `heading` was never set → `""`.

## A real weakness, found in your data

The pattern can't tell a heading from a **code comment**.
`authentication-skill.md` has code blocks with lines like:

    # main.py
    # Reads "Authorization: Bearer <token>" and adds the Authorize button to Swagger.

These start with `#`, so `HEADING_RE` counts them as headings. A chunk
that starts after one gets `heading = "main.py"`. It's a heuristic:
right for most chunks, wrong for some. Day 8's structure-aware chunking
skips code blocks. For today, just know it happens.

------------------------------------------------------------------------

**Takeaway:** use a plain `.replace()` when the text is always the same,
and regex when it varies. `*?` / `+?` stop at the **first** possible
end, which is usually what you want. `HEADING_RE` finds every heading
line with its character position, and `heading_at` returns the last
heading before a chunk's start: **the section the chunk starts in**.

**Two quick checks** (skip them if you like): 1. A file's first chunk
starts at char 0, and its first line is `## Setup`. What does
`heading_at(text, 0)` return, and why? 2. Without `re.MULTILINE`, what
would `HEADING_RE.finditer(text)` give for `1_Overview.md`?

Ask anything, or say "next" for Step 3: `chunk_fixed()` line by line,
including the `assert`, what the tokenizer returns, `offsets` and `n`,
and the `while` loop traced with real numbers.

------------------------------------------------------------------------

## Question 5

hey, cover step3 and 4 at once

## Agent Response 5

Here are Steps 3 and 4 together, with every number taken from a real run
on `1_Overview.md`.

------------------------------------------------------------------------

# Step 3: `chunk_fixed()`, line by line

The full function, so you can follow along:

``` python
def chunk_fixed(text, source, size=200, overlap=40):
    assert 0 <= overlap < size <= MAX_TOKENS - 2, "need overlap < size <= 254"
    enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, verbose=False)
    offsets = enc["offset_mapping"]
    n = len(offsets)

    chunks, start, position = [], 0, 0
    while start < n:
        end = min(start + size, n)
        start_char, end_char = offsets[start][0], offsets[end - 1][1]
        chunks.append({ ...8 fields... })
        if end == n:
            break
        start += size - overlap
        position += 1
    return chunks
```

**Input:** one **whole** file text, its file name, and two numbers
(window size and overlap, both counted in tokens). **Output:** a list of
chunk dicts for **this one file**.

It runs in three parts:

    whole text ──► [A] check the settings ──► [B] tokenize once ──► [C] loop: cut windows ──► list of chunks

## \[A\] The `assert` line

``` python
assert 0 <= overlap < size <= MAX_TOKENS - 2, "need overlap < size <= 254"
```

**What `assert` does:** `assert condition, message` checks the
condition. If it's true, nothing happens and the code continues. If it's
false, Python stops right there with
`AssertionError: need overlap < size <= 254`. It is a guard against bad
settings.

**How to read the condition.** Python lets you chain comparisons, so
this one line is four checks joined by "and":

    0 <= overlap        and
    overlap < size      and
    size <= 254

**Why each check exists:**

  -----------------------------------------------------------------------
  Check                               What goes wrong without it
  ----------------------------------- -----------------------------------
  `0 <= overlap`                      A negative overlap makes the step
                                      bigger than the window, so tokens
                                      between windows get **skipped**.
                                      That text would never be in any
                                      chunk.

  `overlap < size`                    The step is `size − overlap`. If
                                      overlap equals size, the step is 0:
                                      `start` never moves and the loop
                                      **runs forever**.

  `size <= 254`                       When the model embeds a chunk on
                                      Day 3, it adds 2 tokens, `[CLS]`
                                      and `[SEP]`. 254 + 2 = 256, the
                                      model's limit. Anything above 254
                                      would be cut off silently.
  -----------------------------------------------------------------------

You can see the 2 extra tokens on a short text:

    tokenizer("Docker volumes persist")           → [CLS] dock ##er volumes persist [SEP]   = 6 tokens
    the same, with add_special_tokens=False        →       dock ##er volumes persist         = 4 tokens

`MAX_TOKENS - 2` is written that way, rather than as `254`, so the code
shows where the number comes from.

## \[B\] Tokenize the whole text once

``` python
enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True, verbose=False)
```

`text` here is the **whole** file text, all 4,885 characters of
`1_Overview.md`. The three arguments:

  ----------------------------------------------------------------------------------
  Argument                        Meaning                    Why
  ------------------------------- -------------------------- -----------------------
  `add_special_tokens=False`      don't add `[CLS]` at the   We want only the
                                  start and `[SEP]` at the   **content** tokens to
                                  end                        cut windows from.
                                                             `encode()` adds the 2
                                                             special tokens to
                                                             **each chunk** later,
                                                             on Day 3.

  `return_offsets_mapping=True`   for every token, also      This is how we turn
                                  return where it sits in    token windows back into
                                  the text, as               original text.
                                  `(start_char, end_char)`   

  `verbose=False`                 don't print a warning      The tokenizer warns
                                                             "this text is longer
                                                             than the model's
                                                             limit". We know, and
                                                             cutting it is exactly
                                                             what we're about to do.
  ----------------------------------------------------------------------------------

**What comes back.** `enc` is dict-like and has 4 keys:

    ['input_ids', 'token_type_ids', 'attention_mask', 'offset_mapping']

-   `input_ids` holds the token numbers, which the model would use.
-   `token_type_ids` and `attention_mask` are for running the model.
    They aren't needed here.
-   `offset_mapping` is **the only key this function uses**.

``` python
offsets = enc["offset_mapping"]   # [(start_char, end_char), ...] one pair per token
n = len(offsets)                  # number of tokens in the whole file
```

For `1_Overview.md`, **n = 1106**. Some real entries:

  token \#   token        offsets        `text[start:end]` (the original)
  ---------- ------------ -------------- ----------------------------------
  0          `1`          (0, 1)         `1`
  1          `.`          (1, 2)         `.`
  2          `overview`   (3, 11)        `Overview`
  3          `#`          (14, 15)       `#`
  4          `why`        (16, 19)       `Why`
  5          `ll`         (20, 22)       `LL`
  ...                                    
  160        `model`      (666, 671)     `model`
  199        `go`         (852, 854)     `go`
  1105       `3`          (4881, 4882)   `3`

Three things this table shows: 1. **Tokens are lowercased** (`overview`,
`ll`), but slicing with the offsets gives back the original `Overview`
and `LL`. That's why we slice the text with offsets and never turn
tokens back into text with `decode()`. 2. **Spaces and newlines get no
token.** Token 2 ends at char 11 and token 3 starts at char 14.
Characters 11--13 are `" \n\n"`, which is whitespace. They still end up
in the chunk text, because we slice the original text from one token's
start to another token's end. 3. `offsets[i]` answers the question
"**token i lives at which characters?**" That is the bridge from token
numbers to character positions.

## \[C\] The loop: cut windows

### Setup

``` python
chunks, start, position = [], 0, 0
```

This sets three variables at once: - `chunks = []` collects the
results. - `start = 0` is the first token of the current window. -
`position = 0` is the number of the current chunk within this file.

### Each round of the loop

``` python
while start < n:                                    # still tokens left to cover
    end = min(start + size, n)                      # window = tokens[start:end]
```

-   The window normally runs from `start` to `start + 200`. `end` is
    **not** included, as in Python slices, so the window covers tokens
    `start` ... `end − 1`.
-   `min(…, n)`: near the end of the file there may be fewer than 200
    tokens left. Then `end` is just `n`, and the last window is shorter.

``` python
    start_char, end_char = offsets[start][0], offsets[end - 1][1]
```

This is where tokens are turned back into characters: -
`offsets[start][0]` is the **start** character of the window's **first**
token. - `offsets[end - 1][1]` is the **end** character of the window's
**last** token. It uses `end - 1` because `end` itself is outside the
window.

``` python
    chunks.append({
        "id": f"{source}:{position}",          # "1_Overview.md:0"
        "text": text[start_char:end_char],     # slice of the ORIGINAL whole text
        "source": source,                      # "1_Overview.md"
        "position": position,                  # 0, 1, 2 ...
        "start_char": start_char,
        "end_char": end_char,
        "heading": heading_at(text, start_char),   # Step 2: section the chunk starts in
        "n_tokens": end - start,               # 200, or less for the last window
    })
```

The chunk text is **cut from the whole text**, which still holds all
4,885 characters. `heading_at` also gets the **whole** text, because it
has to search for headings from the top of the file.

``` python
    if end == n:          # this window reached the last token: stop
        break
    start += size - overlap      # move forward 160 tokens
    position += 1
```

**Why the `if end == n: break` is needed.** Once a window reaches the
last token, any further window would lie entirely inside the previous
one. Example: a file with n = 360 tokens.

    window 0: tokens   0–199
    window 1: tokens 160–359   ← end == 360 == n
    next start would be 320 < 360, so without break:
    window 2: tokens 320–359   ← 40 tokens that are ALL already in window 1. A useless duplicate chunk.

The `break` stops before that happens.

### The loop traced on `1_Overview.md` (n = 1106, size = 200, overlap = 40, step = 160)

  --------------------------------------------------------------------------------------
  round    start    end        first token →  last token → n_tokens   end == n? next
                               `start_char`   `end_char`                        start
  -------- -------- ---------- -------------- ------------ ---------- --------- --------
  0        0        200        token 0 →      token 199 →  200        no        160
                               **0**          **854**                           

  1        160      360        token 160 →    token 359 →  200        no        320
                               **666**        **1597**                          

  2        320      520        → 1402         → 2327       200        no        480

  3        480      680        → 2160         → 3000       200        no        640

  4        640      840        → 2809         → 3667       200        no        800

  5        800      1000       → 3486         → 4435       200        no        960

  6        960      **1106**   → 4231         → 4882       **146**    **yes →   ---
                    (`min`                                            break**   
                    capped it)                                                  
  --------------------------------------------------------------------------------------

The same thing as a picture:

    tokens:   0 ──────────────────────────────────────────────────────────── 1106
    round 0   [0 ─────── 200)
    round 1          [160 ─────── 360)
    round 2                 [320 ─────── 520)
     ...                                  ...
    round 6                                              [960 ──────── 1106)  146 tokens
                  └─┘ 40 shared tokens = overlap

The result is the 7 chunks you saw in the earlier table.

Something you can see in round 0: chunk 0 ends at char 854, and the text
there is `"…I go"`. The sentence actually continues as "I go deep...".
The window stops after exactly 200 tokens wherever it happens to be,
even in the middle of a sentence. That's the "starts or ends
mid-sentence" problem that `inspect()` flags, and that Day 8 fixes.

------------------------------------------------------------------------

# Step 4: `chunk_all()`

``` python
def chunk_all(docs, size=200, overlap=40):
    return [c for d in docs for c in chunk_fixed(d["text"], d["source"], size, overlap)]
```

## The same thing as two plain loops

That one line is exactly this:

``` python
def chunk_all(docs, size=200, overlap=40):
    result = []
    for d in docs:                                                    # d = one doc dict
        for c in chunk_fixed(d["text"], d["source"], size, overlap):  # c = one chunk dict of that doc
            result.append(c)
    return result
```

  ------------------------------------------------------------------------------------------------------------
  Name                    What it is              Example
  ----------------------- ----------------------- ------------------------------------------------------------
  `docs`                  the list of 12 doc      `[{"source": "1_Overview.md", "text": …}, …]`
                          dicts from              
                          `load_docs()`           

  `d`                     **one** doc dict, a     `{"source": "1_Overview.md", "text": <whole 4,885 chars>}`
                          different one each      
                          round of the outer loop 

  `c`                     **one** chunk dict that `{"id": "1_Overview.md:0", "text": …, …}`
                          `chunk_fixed` returned  
                          for `d`                 
  ------------------------------------------------------------------------------------------------------------

**How to read a list comprehension with two `for`s:** the `for` parts
appear in the **same order** as in the nested loops (outer first, then
inner). The `c` at the very front is what gets appended each time.

## What flows through it

    docs (12 whole texts)
      │
      ├─ d = 1_Overview.md        → chunk_fixed → 7 chunks   ─┐
      ├─ d = 2_Attention_deg...   → chunk_fixed → 11 chunks  ─┤
      ├─ d = 3_Lost_in_the_mid... → chunk_fixed → 12 chunks  ─┤
      ├─ d = DB_Migrations_...    → chunk_fixed → 18 chunks  ─┤
      ├─ ...                                                  ├─► ONE flat list: 609 chunks
      ├─ d = authentication-skill → chunk_fixed → 84 chunks  ─┤
      ├─ d = evolution_strategies → chunk_fixed → 220 chunks ─┤
      └─ d = sentence-t5.md       → chunk_fixed → 85 chunks  ─┘

**Why one flat list and not a list per file?** Without the inner loop
you'd get `[[7 chunks], [11 chunks], …]`, a list of lists. Day 3 needs a
single list so that **row i of the embeddings belongs to `chunks[i]`**.
Each chunk still knows which file it came from through its `source`
field, so flattening loses nothing.

**Why "a window never spans two files":** `chunk_fixed` gets one file's
whole text at a time. Its windows can only cut inside that text. The
last chunk of one file and the first chunk of the next are never mixed.

------------------------------------------------------------------------

**Takeaway:** `chunk_fixed` tokenizes the whole file **once**, moves a
window of `size` tokens forward by `size − overlap` each time, and uses
`offsets` to turn each window into a **slice of the original text**.
`chunk_all` runs that for every file and joins the results into one flat
list, which Day 3 will embed row by row.

**Two quick checks** (skip them if you like): 1. A file has n = 500
tokens. With size = 200 and overlap = 40, what are the `(start, end)`
pairs of its windows, and how many tokens does the last chunk have? 2.
Why does the code use `offsets[end - 1][1]` and not `offsets[end][1]`?

Ask anything, or say "next" for Step 5, `inspect()`.

------------------------------------------------------------------------

## Question 6

proceed to step 5, inspect()

## Agent Response 6

Here is Step 5. All the output shown is from a real run of the code on
your 12 files.

------------------------------------------------------------------------

# Step 5: `inspect()`

**Input:** the flat list of 609 **chunks** from `chunk_all`. It never
sees a whole file. **Output:** nothing is returned. It only **prints**,
so you can judge the chunks with your own eyes before Day 3 embeds them.

It prints 4 things, in order:

    chunks (609 dicts)
       │
       ├─► [A] size statistics + over-limit check     "are any chunks too big for the model?"
       ├─► [B] token-length histogram                 "how are the sizes spread?"
       ├─► [C] 4 quality flags                        "how many chunks are cut badly?"
       └─► [D] 3 random chunks, printed in full       "read them: is this a usable chunk?"

## \[A\] Size statistics and the over-limit check

``` python
sizes = [c["n_tokens"] for c in chunks]
over = [c["id"] for c in chunks if count_tokens(c["text"]) > MAX_TOKENS]
print(f"Chunks: {len(chunks)} | tokens min/median/max: "
      f"{min(sizes)}/{statistics.median(sizes)}/{max(sizes)}")
print(f"Over {MAX_TOKENS} tokens (must be 0): {len(over)} {over[:5]}")
```

  ---------------------------------------------------------------------------------------------------------
  Line                                                                  What it makes
  --------------------------------------------------------------------- -----------------------------------
  `sizes = [c["n_tokens"] for c in chunks]`                             A list of 609 numbers, one per
                                                                        chunk, taken from the `n_tokens`
                                                                        field that `chunk_fixed` stored.

  `over = [c["id"] for c in chunks if count_tokens(c["text"]) > 256]`   **Re-counts** every chunk's text
                                                                        with the tokenizer and keeps the
                                                                        ids of any chunk over 256.

  `statistics.median(sizes)`                                            The middle value when the sizes are
                                                                        sorted.

  `over[:5]`                                                            At most the first 5 ids, so the
                                                                        line can't get huge.
  ---------------------------------------------------------------------------------------------------------

Real output:

    Chunks: 609 | tokens min/median/max: 64/200/200
    Over 256 tokens (must be 0): 0 []

-   The median is 200: almost every chunk is a full window.
-   The minimum, 64, is the leftover last window of some file.

**Why re-count instead of trusting `n_tokens`?** The two numbers are
measured differently:

  ----------------------------------------------------------------------------
                               How it's counted        Includes
                                                       \[CLS\]/\[SEP\]?
  ---------------------------- ----------------------- -----------------------
  `n_tokens`                   `end − start`: tokens   no
                               taken from the **whole  
                               file's** tokenization   

  `count_tokens(chunk text)`   the chunk text          yes (+2)
                               tokenized **on its      
                               own**, exactly as       
                               `encode()` will see it  
                               on Day 3                
  ----------------------------------------------------------------------------

Normally the re-count is just `n_tokens + 2`. For example,
`1_Overview.md:0` has `n_tokens` 200 and a re-count of 202. In **13
chunks** the two differ by a token or two, because a window can start or
end in the middle of a word, and that piece tokenizes differently when
it's on its own:

    3_Lost_in_the_middle.md:11    n_tokens 82    re-count 85   (expected 84)
    attention.md:65               n_tokens 200   re-count 200  (expected 202)

The model's 256 limit applies to what `encode()` actually sees, so the
check uses the re-count. Today the result is 0 over the limit, and that
is what lets Day 3 trust every chunk to be embedded in full.

## \[B\] The token-length histogram

``` python
for low in range(0, 200, 25):
    count = sum(low < s <= low + 25 for s in sizes)
    print(f"  {low + 1:>3}-{low + 25:<3} {count:>4} {'#' * (count // 10)}")
```

  -----------------------------------------------------------------------
  Piece                               Meaning
  ----------------------------------- -----------------------------------
  `range(0, 200, 25)`                 `low` takes the values 0, 25, 50
                                      ... 175, giving 8 buckets

  `low < s <= low + 25`               Is size `s` in this bucket? This
                                      gives `True` or `False`

  `sum(…)`                            Python counts `True` as 1 and
                                      `False` as 0, so the sum is the
                                      **number of chunks in the bucket**

  `{low + 1:>3}`                      Prints the bucket's label
                                      right-aligned in 3 characters, so
                                      the columns line up

  `'#' * (count // 10)`               One `#` for every 10 chunks: a text
                                      bar chart
  -----------------------------------------------------------------------

Real output:

        1-25     0
       26-50     0
       51-75     2
       76-100    2
      101-125    2
      126-150    1
      151-175    3
      176-200  599 ###########################################################

599 of 609 chunks are full windows. The other 10 are the leftover last
chunks of files, one per file at most. Fixed-size chunking makes sizes
almost identical, so the histogram looks like this. On Day 8, when you
chunk by headings, the sizes will spread out, and this same histogram
will show it.

## \[C\] The 4 quality flags

### The dict of tests

``` python
BAD_CHUNK_FLAGS = {
    "starts mid-sentence":       lambda t: t[:1].islower(),
    "cuts a code block":         lambda t: t.count("```") % 2 == 1,
    "table rows without header": lambda t: t.lstrip().startswith("|") and "---" not in t[:400],
    "ends with a heading":       lambda t: bool(re.search(r"\n#{1,6} [^\n]*$", t.rstrip())),
}
```

It's a dict: the **name** of a problem maps to a **small test
function**.

**What `lambda` is:** a one-line function without a name.
`lambda t: t[:1].islower()` is the same as:

``` python
def test(t):
    return t[:1].islower()
```

Each test takes one chunk's text `t` and returns `True` (the problem is
there) or `False`.

### Each test, with a real flagged chunk

**1. "starts mid-sentence": `t[:1].islower()`** - `t[:1]` is the first
character. It uses `[:1]` rather than `[0]` because `t[0]` crashes on
empty text, while `t[:1]` just gives `""`. - `.islower()` asks whether
that character is a lowercase letter. - Flagged example,
`1_Overview.md:1`:
`model gets worse with long context” is not one problem. It is four different problems…`
The real sentence began earlier, in chunk 0. On its own, this chunk
starts with half a thought. - Count: **271**. This is a **lower bound**:
a chunk that starts mid-sentence on a capital letter, a number or a
bracket isn't caught.

**2. "cuts a code block": ```` t.count("```") % 2 == 1 ````** - A
complete code block has 2 fences, one opening and one closing.
```` t.count("```") ```` counts the fences in the chunk. - `% 2 == 1`
asks whether the count is odd. An odd count means a block was opened and
not closed, or closed and not opened. Either way, the window cut through
a code block. - Flagged example,
`DB_Migrations_Alembic_Revision_Notes.md:3`. It starts **inside** a code
block: `.py.mako       └── versions/        (empty at first)` ← only the
closing fence is in this chunk \`\`\` - Count: **26**.

**3. "table rows without header":
`t.lstrip().startswith("|") and "---" not in t[:400]`** - `t.lstrip()`
removes spaces and newlines at the start. `.startswith("|")` asks
whether the chunk begins with a table row. - `"---" not in t[:400]` asks
whether there is no `|---|---|` separator line near the top. In
markdown, that line sits right under the header row. If it's missing,
the header was left in the previous chunk. - Flagged example,
`Docker_Revision_Notes.md:23`:
`` |survives|   |`docker`|`rmi`(delete image)|no effect|   |`docker`|`volume rm pgdata`|**permanent** … ``
You can read "no effect" and "permanent", but **of what**? The column
names are in chunk 22. This is the `compose down -v` problem from
concept 6. - Count: **16**.

**4. "ends with a heading":
`bool(re.search(r"\n#{1,6} [^\n]*$", t.rstrip()))`** - `t.rstrip()`
removes trailing spaces and newlines, so the text ends on its last real
character. - The regex, piece by piece:

  -----------------------------------------------------------------------
  Piece                               Meaning
  ----------------------------------- -----------------------------------
  `\n`                                a newline (a heading starts a new
                                      line)

  `#{1,6}`                            1--6 `#` and a space

  `[^\n]*`                            any characters **except** a
                                      newline. `[^…]` means "not these".
                                      So it stays on that one line.

  `$`                                 the end of the **whole** text.
                                      There's no `re.MULTILINE` here, on
                                      purpose.
  -----------------------------------------------------------------------

Together: "the **last line** of the chunk is a heading." - `re.search`
returns a match object or `None`. `bool(...)` turns that into `True` or
`False`. - Flagged example, `3_Lost_in_the_middle.md:6`: \`\`\` ...the
first token or a few tokens, not the whole opening section.

\## Hypothesis 3: recency \`\`\` The heading ends this chunk, but the
content under it is in the next chunk. This chunk holds a title with no
content, and the next chunk holds content without its title. - Count:
**8**.

### The loop that runs the tests

``` python
for name, check in BAD_CHUNK_FLAGS.items():
    flagged = [c for c in chunks if check(c["text"])]
    example = flagged[0]["id"] if flagged else "-"
    print(f"  {name:<28} {len(flagged):>4}   e.g. {example}")
```

  -----------------------------------------------------------------------------------------
  Line                                                  What it does
  ----------------------------------------------------- -----------------------------------
  `for name, check in ….items()`                        Each round gives one pair: the
                                                        problem's name and its test
                                                        function.

  `flagged = [c for c in chunks if check(c["text"])]`   Runs that test on all 609 chunk
                                                        texts and keeps the chunks that
                                                        fail it.

  `flagged[0]["id"] if flagged else "-"`                The id of the first flagged chunk,
                                                        so you know where to look. If
                                                        nothing was flagged, it prints `-`.
  -----------------------------------------------------------------------------------------

Real output:

      starts mid-sentence           271   e.g. 1_Overview.md:1
      cuts a code block              26   e.g. DB_Migrations_Alembic_Revision_Notes.md:3
      table rows without header      16   e.g. Docker_Revision_Notes.md:23
      ends with a heading             8   e.g. 3_Lost_in_the_middle.md:6

These are **heuristics**: simple tests that point your eyes at likely
problems. They don't prove a chunk is bad, they miss some bad chunks,
and they don't fix anything. The fixes come on Day 8, and these same
counts will show whether those fixes helped.

## \[D\] Three random chunks to read

``` python
for c in random.Random(0).sample(chunks, 3):
    print(f"\n--- {c['id']} | heading: {c['heading']!r} | {c['n_tokens']} tokens")
    print(c["text"])
```

  -----------------------------------------------------------------------
  Piece                               Meaning
  ----------------------------------- -----------------------------------
  `random.Random(0)`                  A random-number generator with a
                                      fixed **seed**, 0. The same seed
                                      gives the same "random" picks on
                                      every run, so you and I see the
                                      same 3 chunks.

  `.sample(chunks, 3)`                Picks 3 **different** chunks.

  `{c['heading']!r}`                  `!r` prints the value with quotes,
                                      so an empty heading shows as `''`
                                      instead of nothing.
  -----------------------------------------------------------------------

The first pick in the real run:

    --- evolution_strategies.md:90 | heading: 'References' | 200 tokens
    D. Stream of search (sos): Learning to search in language, 2024. URL https://arxiv. org/abs/2404.03683.
    - Gandhi, K., Chakravarthy, A. K., … Cognitive behaviors that enable selfimproving reasoners …

This is a reference list from the paper. No question you'd ask your RAG
app is answered by it, but it will still be embedded and can show up in
search results. This is the boilerplate finding: **76 of the 609 chunks
(12%) are reference lists like this.**

The question to ask for each printed chunk: **"Could the LLM answer a
real question from this chunk alone?"**

## The last block: `if __name__ == "__main__":`

``` python
if __name__ == "__main__":
    docs = load_docs()
    print(f"Loaded {len(docs)} documents")
    chunks = chunk_all(docs, size=200, overlap=40)
    inspect(chunks)
```

-   When you **run** the file (`uv run python day2/chunking.py`), Python
    sets `__name__` to `"__main__"`, so this block runs.
-   When Day 3's `ingest.py` **imports** this file to use `load_docs`
    and `chunk_all`, `__name__` is `"chunking"`, so this block is
    skipped. Day 3 gets the functions without the printing.

This block is also the **whole program flow** in 4 lines: load → chunk →
inspect.

------------------------------------------------------------------------

**Takeaway:** `inspect()` is how you **look at** your chunks before
trusting them. It shows whether every chunk fits the model (re-count,
must be 0), how sizes are spread (histogram), how many chunks are likely
cut badly (flags, which are a lower bound), and what real chunks look
like (read 3). It fixes nothing. It gives you numbers you can compare
after each change on Day 8.

**Two quick checks** (skip them if you like): 1. Why does the "ends with
a heading" regex leave out `re.MULTILINE`, when `HEADING_RE` needs it?
2. A chunk starts with `"(see above) the volume is kept"`. Does flag 1
catch it, and why or why not?

That finishes the code walkthrough. Two things are left to close Day
2: 1. Run `uv run python day2/chunking.py` from `Working/` yourself. 2.
Create `Working/notes.md` with the 4 flag counts above and 2--3 bad
chunks in your own words, for example the headerless Docker table and
the references chunk. That is Day 2's "done when": you can point to a
bad chunk and say why it's bad.

After that comes **Day 3: indexing and retrieval**. Ask anything about
`inspect()` first if you like.

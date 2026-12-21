# RAG From Scratch — Engineering Notes & Failure Log

## Day 6 Summary: Break It On Purpose

Ran 15 stress-test questions across 5 categories (`Working/day6/break_test.py`), saving every full prompt to `Working/day6/prompt_logs.jsonl` and results to `Working/day6/results.json`.

**Corpus (updated after deleting `evolution_strategies.md` and `sentence-t5.md`):** 10 `.md` files → **304 chunks** (down from 12 files / 609 chunks).

- **Passed:** 7/15 (`T4`, `T5`, `T6` exact commands; `T7` MinIO+Compose; `T10`, `T11`, `T12` out-of-scope refusals)
- **Failed / Partial:** 8/15 (`T1`, `T2`, `T3`, `T8`, `T9` failed outright with `"I don't know"`; `T13`, `T14`, `T15` partial due to vagueness or missing `compose down -v` chunk)

---

## Failure Table (Day 5 + Day 6, Proven from Prompt Logs)

| ID | Category | Question | Outcome | Retrieved Top-5 IDs (score) | Earliest Failure Stage | Exact Cause (from log) | Week 2 Fix |
|---|---|---|---|---|---|---|---|
| D5 | Repeatability / Paraphrase *(pre-cleanup 12-file run)* | Why do LLMs answer worse when important facts sit in the middle of a prompt? | Flipped across identical runs (`"I don't know"` vs answering) | `3_Lost_in_the_middle.md:0` (0.507), `:10` (0.404), `:11` (0.383), `evolution_strategies.md:79` (0.391), `1_Overview.md:0` (0.482) | **Retrieval** (+ prompt tie-break) | Body chunks explaining Hypotheses 1–3 missed; chunk `[1]` says `"nobody fully knows why"`, creating a token-1 tie (`"I"` vs `"Based"`) flipped by GPU rounding at `temperature=0.0` | Better chunking + heading prefix (Day 8), reranking (Day 11), clearer refusal rule |
| T1 | Paraphrased | How do I revert my most recent schema change? | `"I don't know"` (fail) | `DB_Migrations_Alembic_Revision_Notes.md:0` (0.451), `auth-skill:9` (0.393), `:16` (0.370), `:10` (0.382), `:1` (0.432) | **Retrieval** | Missed `DB_Migrations_Alembic_Revision_Notes.md:13` (which contains `downgrade -1` / `"undo the last applied migration"`); intro/overview chunks beat the command table | Better chunking + heading prefix (Day 8), cross-encoder reranking (Day 11) |
| T2 | Paraphrased | How can I expose a private object briefly without opening the whole bucket? | `"I don't know"` (fail) | `MinIO_Revision_Notes.md:6` (0.357), `:2` (0.313), `Docker_Revision_Notes.md:11` (0.292), `:7` (0.299), `:8` (0.330) | **Chunking + Retrieval** | `MinIO_Revision_Notes.md:8` was cut mid-table right at `"a presigned URL*"` — the expiration/temporary-access explanation fell into `:9` (not retrieved) | Structure-aware chunking (Day 8) + reranking (Day 11) |
| T3 | Paraphrased | Why do LLMs struggle to find a fact buried inside a huge prompt? | `"I don't know"` (fail) | `3_Lost_in_the_middle.md:0` (0.505), `:11` (0.402), `:8` (0.358), `:10` (0.369), `1_Overview.md:0` (0.469) | **Retrieval + Generation** | After removing `evolution_strategies.md`, `3_Lost_in_the_middle.md:8` (*Hypothesis 3: recency*) entered top-5 at **position 3 (middle)**, while Hypotheses 1–2 were still missed and chunk `[1]` says `"nobody fully knows why"`, so Gemini still refused | Better chunking (Day 8), reranking (Day 11), clearer refusal rule |
| T8 | Multi-file | What are the differences between attention degradation and lost in the middle? | `"I don't know"` (fail) | `2_Attention_degradation.md:0` (0.502), `:9` (0.477), `:3` (0.440), `1_Overview.md:2` (0.464), `:4` (0.488) | **Chunking + Retrieval** | `1_Overview.md:2` cut right after heading `### 3. Lost in the middle\n\nThis`; 4 of 5 slots went to `2_Attention_degradation.md`, starving `3_Lost_in_the_middle.md` | Structure-aware chunking (Day 8), diversity/reranking (Day 11) |
| T9 | Multi-file | How do Postgres volumes in Docker work together with Alembic migrations? | `"I don't know"` (fail) | `Docker_Revision_Notes.md:21` (0.619), `:23` (0.607), `:27` (0.597), `:24` (0.604), `Docker_Quick_Reference_1.md:15` (0.610) | **Retrieval** (+ Chunking) | All 5 slots went to Docker chunks (0 Alembic chunks retrieved); `:23` is also a headerless table chunk (`\|survives\|`) | Structure-aware chunking (Day 8), retrieve 30 → rerank (Day 11), query decomposition later (LangGraph) |
| T13 | Vague | How does caching work? | Partial (only KV/prompt caching) | 5/5 chunks from `LLM_Inference_Prefill_Decode_Batching_Latency_and_Cost.md` | **Retrieval** (query ambiguity) | Missed Docker layer caching in `Docker_Quick_Reference_1.md` / `Docker_Revision_Notes.md` because one doc dominated top-5 | Clarify query / reranking / multi-source retrieval |
| T14 | Vague | What deletes data? | Partial (missed `docker compose down -v`) | `Docker_Revision_Notes.md:20` (0.521), `:16` (0.474), `Docker_Quick_Reference_1.md:15` (0.398), `:14` (0.439), `Docker_Revision_Notes.md:22` (0.498) | **Retrieval** | Missed `Docker_Revision_Notes.md:23` (the table row containing `compose down -v` and `permanently deleted`) | Structure-aware chunking (Day 8) + reranking (Day 11) |
| T15 | Vague | Why does it get slow? | Partial (only LLM inference) | 5/5 chunks from `LLM_Inference_Prefill_Decode_Batching_Latency_and_Cost.md` | **Query ambiguity** | "it" is unspecified; LLM notes matched best | Clarifying question / query rewriting later |

---

## Day 6 Observations That Matter Most

1. **Out-of-scope refusals worked cleanly:** `T10` (Kubernetes), `T11` (React), and `T12` (Redis) all returned `"I don't know based on the provided notes."` with empty `cited_sources`.
2. **Exact-command queries worked here (`T4`, `T5`, `T6`), while paraphrases failed (`T1`, `T2`, `T3`):** Why? Because intro/summary chunks and neighbors dominated top-5 while the actual table/body chunks were cut mid-table (`T2` `MinIO:8`, `T8` `1_Overview:2`, `T9` `Docker:23`).
3. **One topic monopolizes top-5 on multi-file and vague queries (`T8`, `T9`, `T13`, `T15`):** All 4–5 slots went to whichever file scored highest, completely shutting out the second file.
4. **Day 2 bad-chunk cuts directly caused real Day 6 failures:** `MinIO_Revision_Notes.md:8` (cut mid-sentence), `1_Overview.md:2` (ends with heading), and `Docker_Revision_Notes.md:23` (table without header) all showed up inside failed prompts.
5. **Removing the two big research papers (`evolution_strategies.md`, `sentence-t5.md`) cut the index in half (609 → 304 chunks):** On `T3`, removing `evolution_strategies.md` freed a top-5 slot so `3_Lost_in_the_middle.md:8` entered position 3 (middle), though Gemini still refused because `:0` says `"nobody fully knows why"` and Hypotheses 1–2 were still missed.

---

## Day 7: Week 1 Retrieval Baseline (`Working/eval/questions.json`, `Working/eval/eval_retrieval.py`)

**Corpus:** 10 `.md` files → **304 chunks** (`size=200`, `overlap=40`, fixed token windows, MiniLM-L6-v2).
**Eval set:** 35 questions (`31` in-scope + `4` `out_of_scope` skipped during retrieval metrics), all expected snippets verified present in `Working/day3/chunks.jsonl`. Saved to `Working/eval/baseline_day7.json`.

| Experiment | Chunks | hit@1 | hit@3 | hit@5 | hit@10 | MRR@10 |
|---|---|---|---|---|---|---|
| **Day 7 Baseline** (fixed 200/40, bi-encoder only) | 304 | **0.452** | **0.710** | **0.774** | **0.871** | **0.594** |

**By category (baseline):**
- `factual` (`n=12`): `hit@5 = 0.917` | `MRR@10 = 0.778`
- `exact_command` (`n=6`): `hit@5 = 0.833` | `MRR@10 = 0.599`
- `paraphrased` (`n=10`): `hit@5 = 0.800` | `MRR@10 = 0.533`
- `multi_file` (`n=3`): `hit@5 = 0.000` | `MRR@10 = 0.048`

**Top-5 misses (7/31):** `Q1` (rank 6), `Q16` (rank 7, `auto_error=False`), `Q31` (rank 7, multi-file), `Q7` (`>10`), `Q26` (`>10`), `Q29` (`>10`, multi-file), `Q30` (`>10`, multi-file).
Notice the **+9.7% gap between `hit@5` (77.4%) and `hit@10` (87.1%)** — 3 of the 7 misses are already sitting at ranks 6–7, ready for Day 8 heading prefixes, Days 9–10 BM25/hybrid, and Day 11 cross-encoder reranking.

---

## Ranked Week 2 Priorities (from this table)

1. **Day 7 (next):** Turn these cases + 20–25 more into `eval/questions.json` and measure baseline `hit@k` and `MRR`.
2. **Day 8 (Chunking strategies):** Fixes `T2`, `T8`, `T9`'s broken table/heading cuts (`MinIO:8`, `1_Overview:2`, `Docker:23`) and adds heading prefixes so body chunks beat generic intros.
3. **Days 9–10 (BM25 + Hybrid RRF):** Protects exact flags/commands when corpus grows beyond 12 files.
4. **Day 11 (Cross-encoder reranking):** Fixes `T1`, `T3`, `T8`, `T14` where the right chunk is near top-30 but buried below intro/adjacent chunks.
5. **Day 12 (Chroma + metadata filters):** Filters boilerplate (`References`, `Acknowledgments`) and scopes queries by topic/source.

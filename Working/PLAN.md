# 2-week plan: RAG in plain Python

**Stack:** `sentence-transformers/all-MiniLM-L6-v2` (embeddings) · `gemini-3.5-flash-lite` (LLM) · the `.md` files in `data/` (data) · NumPy, then Chroma (storage)

**Every day:** about 1.5–2 hours learning, 5 hours building, 30–60 minutes writing notes.

**How we work each day:** Tell Claude "Day N". Claude explains the concept and asks you 3–5 quiz questions. You write the code. You paste it to Claude for review and get hints rather than fixes. At the end of the day you add what broke and why to `notes.md`.

**Overall idea:** Week 1 builds a working pipeline and then breaks it on purpose. Week 2 improves it, and every change has to be backed by a number from your eval.

---

## Week 1: build it end to end

### Day 1: Embeddings intuition
- **Learn:** How bi-encoders work and how they differ from decoder LLMs. Mean pooling, normalization, and cosine similarity versus dot product. Facts about MiniLM: 384 dimensions, and a **256-token limit, beyond which text is silently cut off**. This matters on Day 2.
- **Build:** Set up a virtual environment and install `sentence-transformers`. Write 15 sentences from your own topics (Docker, Alembic, attention, MinIO) and print a similarity matrix. Include tricky pairs: a paraphrase, a negation ("X is safe" vs "X is not safe"), and the same keyword with a different meaning.
- **You should be able to explain:** why the negation pair still scores high, and what that means for RAG.

### Day 2: Loading and chunking
- **Learn:** Why we chunk at all, the trade-off between precision and context, counting in tokens versus characters, and what overlap is for.
- **Build:** Write `load_docs()` and `chunk_fixed(text, size, overlap)`, measuring size in tokens with MiniLM's tokenizer. Store metadata with each chunk: source, chunk_id and position. Print chunks and read them. Plot chunk lengths and look for any chunk longer than 256 tokens.
- **You're done when:** you can point to a bad chunk and say why it's bad.

### Day 3: Indexing and retrieval
- **Learn:** How brute-force search works, and why exact search is fine at your scale. Get the idea of approximate nearest neighbour (ANN) search and HNSW at the concept level only.
- **Build:** `ingest.py` embeds chunks in batches and saves `embeddings.npy` and `chunks.jsonl`. Write `search(query, k)`, which is one matrix multiplication plus a top-k. Write 20 real questions and read every result.

### Day 4: Generation
- **Learn:** How a RAG prompt is put together: instructions, context, the question, "answer only from the context, otherwise say you don't know", and citations. Also how context order affects answers; connect this to your own "Lost in the middle" notes.
- **Build:** `generate.py` calls `gemini-3.5-flash-lite`. `answer(q)` returns the answer and its sources. **Log the full prompt** for every call.

### Day 5: FastAPI service
- **Build:** `POST /ingest` and `POST /ask` with Pydantic models. Load the model and index once at startup using `lifespan`. Return the sources, their scores and the **time spent in each stage** (embed, search, LLM).
- **Learn:** where latency actually goes.

### Day 6: Break it on purpose
- **Learn:** How to classify failures: the data is missing, retrieval missed, or the LLM got it wrong even with the right chunks.
- **Build:** Throw these at your system:
  - paraphrased questions
  - exact keywords and commands, such as `alembic downgrade -1` or `docker compose down -v`
  - questions whose answers span several files
  - out-of-scope questions
  - vague questions

  Record each failure in a table in `notes.md` with its likely cause.

### Day 7: Eval set v1, and a lighter day
- **Build:** `eval/questions.json` with 30–40 questions, each with its expected source file, an expected text snippet and a reference answer. Write `eval_retrieval.py` to compute **hit@k** and **MRR**, and record your **baseline numbers**.
- **Review:** Claude quizzes you on all of week 1.

---

## Week 2: make retrieval good, measuring every change

### Day 8: Chunking strategies
- Try chunking by markdown heading, recursive splitting, and a sweep over size and overlap. Also try adding the heading path to the start of each chunk's text.
- **Run the eval after each change** and fill a results table.

### Day 9: BM25 (keyword search)
- **Learn:** TF, IDF, the saturation parameter `k1` and length normalization `b`, and how tokenization affects results.
- **Build:** BM25 with `rank_bm25`. Compare BM25 and vector search on the eval: which questions does each one win, and why?

### Day 10: Hybrid search
- **Learn:** Why raw scores from BM25 and vector search can't be compared. Reciprocal rank fusion (RRF) with k=60, compared with weighted min-max normalization.
- **Build:** a hybrid retriever, then run the eval.

### Day 11: Reranking
- **Learn:** Cross-encoders compared with bi-encoders. A cross-encoder attends over the query and the document together. Why we "retrieve 30, rerank to 5".
- **Build:** `cross-encoder/ms-marco-MiniLM-L-6-v2`. Measure the gain in quality **and** the extra latency.

### Day 12: Chroma and metadata
- Move from NumPy to Chroma, and check that your eval scores don't change.
- Add metadata filters (source, topic tag) and learn the difference between filtering before and after the search.
- Make re-ingestion incremental by hashing each chunk's content, so that only changed documents get re-embedded.

### Day 13: Evaluating the answers
- Use Gemini as an LLM judge for faithfulness, relevance and correctness against your reference answers.
- **Check the judge:** grade 10 answers yourself and compare with its grades.
- Take a quick look at Ragas so you know what it automates.

### Day 14: Consolidate
- Pick the final pipeline configuration based on your numbers.
- Write a README with the results table and the reasoning behind each decision, and push it to GitHub.
- **Final test:** without notes, draw the system and explain every design choice to Claude, who pushes back on each one.

---

## Project layout by the end
```
rag-from-scratch/
  data/                 # your 12 .md files
  ingest.py  chunking.py  retrieve.py  rerank.py  generate.py  api.py
  eval/questions.json  eval_retrieval.py  eval_answers.py
  notes.md  README.md
```

## "Comfortable as a real engineer" means you can:
- explain why a given chunk was or wasn't retrieved
- say whether a bad answer came from retrieval or from generation, and prove it with logs
- show with eval numbers that a change helped, rather than relying on how it feels
- explain the trade-offs: chunk size, BM25 vs vector search, reranking vs latency

## Reading for the whole two weeks
- sbert.net docs (sentence-transformers)
- Pinecone's Learning Center articles on chunking, hybrid search and rerankers
- The 2009 RRF paper by Cormack et al. (two pages)
- Your own "Lost in the middle" notes in `data/`

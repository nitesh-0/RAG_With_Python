"""
Day 1: Embeddings intuition.

Learning copy (read-only: explanations + experiments; the runnable version is Working/day1/embeddings.py).

Originally run from the project root:
    uv run python day1/embeddings.py

Parts:
    1. Load the model and look at its basic facts.
    2. See how text is split into tokens.
    3. Embed our own sentences and print a similarity matrix.
    4. Top-3 nearest neighbours of each sentence.
    5. Check the interesting pairs one by one.
    6. Truncation experiment: what happens after 256 tokens.
"""

from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

DATA_DIR = Path(__file__).parent.parent / "data"


# ---------------------------------------------------------------------------
# Part 1: Load the model
# ---------------------------------------------------------------------------
print("=" * 70)
print("PART 1: The model")
print("=" * 70)

# First run downloads ~90 MB to ~/.cache/huggingface. Later runs load from disk.
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

print("Embedding size (numbers per text):", model.get_embedding_dimension())
print("Max tokens per text (rest is cut): ", model.max_seq_length)
print("Vocabulary size:                   ", model.tokenizer.vocab_size)
print("Pipeline steps inside the model:")
print(model)  # shows: Transformer -> Pooling (mean) -> Normalize


# ---------------------------------------------------------------------------
# Part 2: Tokens (concept 3)
# ---------------------------------------------------------------------------
print()
print("=" * 70)
print("PART 2: How text becomes tokens")
print("=" * 70)

for text in [
    "How do I revert my most recent schema change?",
    "uv run alembic downgrade -1",
    "MinIO stores objects in buckets.",
]:
    ids = model.tokenizer(text)["input_ids"]  # includes [CLS] and [SEP]
    tokens = model.tokenizer.convert_ids_to_tokens(ids)
    print(f"\n{text}")
    print(f"  {len(text.split())} words -> {len(ids)} tokens: {tokens}")


# ---------------------------------------------------------------------------
# Part 3: Embed our own sentences and build the similarity matrix
# ---------------------------------------------------------------------------
print()
print("=" * 70)
print("PART 3: Similarity matrix")
print("=" * 70)

sentences = [
    # paraphrase pair 1 (same meaning, different words)
    "Docker volumes keep data even after the container is removed.",
    "Data stored in a volume survives when you delete the container.",
    # paraphrase pair 2
    "Alembic autogenerate compares your models with the database and writes a migration.",
    "Running autogenerate makes Alembic detect schema differences and create the migration script for you.",
    # negation pair (differ by one word)
    "Running alembic downgrade in production is safe.",
    "Running alembic downgrade in production is not safe.",
    # same word "head", different meaning
    "alembic upgrade head applies all migrations up to the latest revision.",
    "Multi-head attention runs several attention heads in parallel.",
    # question and its answer (almost no shared words)
    "How do I revert my most recent schema change?",
    "uv run alembic downgrade -1 undoes the last applied migration.",
    # exact flag difference
    "docker compose down -v also removes the named volumes.",
    "docker compose down stops and removes the containers.",
    # rare term vs everyday word ("MinIO" is tokenized as "mini" + "##o")
    "MinIO is an S3-compatible object storage server.",
    "The Mini Cooper is a small car.",
    # unrelated filler
    "I had pasta for dinner yesterday.",
]

# One vector of 384 numbers per sentence, each with length 1.
embeddings = model.encode(sentences, normalize_embeddings=True)
print("Shape of embeddings:", embeddings.shape, "(sentences x numbers)")
print("Length of first vector:", round(float(np.linalg.norm(embeddings[0])), 4))

# Vectors have length 1, so cosine similarity = dot product.
# (15 x 384) @ (384 x 15) -> (15 x 15): every sentence against every sentence.
similarity = embeddings @ embeddings.T

print("\nSentence labels:")
for i, s in enumerate(sentences):
    print(f"  S{i:<2} {s}")

print("\n      " + "".join(f"S{j:<5}" for j in range(len(sentences))))
for i in range(len(sentences)):
    row = "".join(f"{similarity[i, j]:<6.2f}" for j in range(len(sentences)))
    print(f"S{i:<4} {row}")


# ---------------------------------------------------------------------------
# Part 4: Top-3 nearest neighbours of each sentence
# ---------------------------------------------------------------------------
print()
print("=" * 70)
print("PART 4: Top-3 nearest neighbours")
print("=" * 70)

for i, s in enumerate(sentences):
    scores = similarity[i].copy()
    scores[i] = -1  # ignore the sentence itself (it always scores 1.0)
    top3 = np.argsort(scores)[::-1][:3]  # indices of the 3 highest scores
    print(f"\nS{i}: {s}")
    for j in top3:
        print(f"    {scores[j]:.3f}  S{j}: {sentences[j]}")


# ---------------------------------------------------------------------------
# Part 5: The interesting pairs, one by one
# ---------------------------------------------------------------------------
print()
print("=" * 70)
print("PART 5: Pairs to think about")
print("=" * 70)

pairs = [
    (0, 1, "paraphrase (should be HIGH)"),
    (2, 3, "paraphrase (should be HIGH)"),
    (4, 5, "negation: 'safe' vs 'not safe' (concept 10 says: surprisingly HIGH)"),
    (6, 7, "same word 'head', different meaning (should be LOW)"),
    (8, 9, "question vs its answer, few shared words (compare with next line)"),
    (8, 4, "question vs a related but non-answer sentence"),
    (10, 11, "differ only by the -v flag (concept 10 says: HIGH)"),
    (12, 13, "'MinIO' vs 'Mini Cooper' (any pull from the word 'mini'?)"),
    (0, 14, "unrelated (should be near 0)"),
]
for i, j, note in pairs:
    print(f"{similarity[i, j]:.3f}  S{i} vs S{j}: {note}")


# ---------------------------------------------------------------------------
# Part 6: Truncation experiment (concept 9)
# ---------------------------------------------------------------------------
print()
print("=" * 70)
print("PART 6: What happens after 256 tokens")
print("=" * 70)


def count_tokens(text):
    # verbose=False hides a warning about texts longer than 256 tokens:
    # here we only COUNT tokens, we don't feed them to the model.
    return len(model.tokenizer(text, verbose=False)["input_ids"])  # includes [CLS] and [SEP]


# Find the first section of the Docker notes that is longer than 300 tokens.
doc = (DATA_DIR / "Docker_Revision_Notes.md").read_text()
sections = doc.split("\n## ")
long_section = next(s for s in sections if count_tokens(s) > 300)

print("Section starts with:", repr(long_section[:80]), "...")
print("Tokens in this section:", count_tokens(long_section), "(limit is", model.max_seq_length, ")")

unrelated = "I had pasta for dinner yesterday and then went for a long walk in the park."

text_a = long_section                     # original
text_b = long_section + "\n\n" + unrelated  # unrelated text added at the END
text_c = unrelated + "\n\n" + long_section  # unrelated text added at the START

vec_a, vec_b, vec_c = model.encode([text_a, text_b, text_c], normalize_embeddings=True)

print(f"\noriginal vs (original + unrelated END):   {vec_a @ vec_b:.4f}")
print(f"original vs (unrelated START + original): {vec_a @ vec_c:.4f}")
print("\nQuestion for your notes.md: why is the first number exactly 1.0 but the second is not?")

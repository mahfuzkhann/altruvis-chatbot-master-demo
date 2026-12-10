"""
app/rag.py - RAG = "Retrieval Augmented Generation".

Plain words: the AI does not know the client's business. So for every question we
(1) FIND the few text pieces ("chunks") most related to the question, then
(2) paste them into the prompt so the AI answers from them.

Why not FAISS/ChromaDB? They need "embeddings" (extra API calls, extra installs).
For one small business website, simple keyword scoring (BM25) is free, instant,
needs zero extra libraries, and is easy for you to read and debug.
"""
import json
import math
import re
from collections import Counter

from .config import KNOWLEDGE_PATH

# Tiny words that appear everywhere and say nothing ("the", "is"). Ignoring them
# makes matching focus on meaningful words like "whitening" or "price".
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "to", "of", "and", "or", "in", "on",
    "at", "for", "with", "do", "does", "you", "your", "we", "our", "i", "me", "my", "it",
    "this", "that", "can", "how", "what", "when", "where", "which", "who", "have", "has",
    "any", "about", "there", "if", "so", "please", "hi", "hello",
}


def tokenize(text: str) -> list[str]:
    """Lowercase the text and split it into words. \\w+ also handles non-English letters."""
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOPWORDS and len(w) > 1]


def load_chunks() -> list[dict]:
    """Load chunks saved by setup_client.py. Returns [] if setup was not run yet."""
    if not KNOWLEDGE_PATH.exists():
        return []
    with open(KNOWLEDGE_PATH, "r", encoding="utf-8") as f:
        return json.load(f).get("chunks", [])


def search(query: str, top_k: int = 4) -> list[dict]:
    """Return the top_k chunks that best match the query, using BM25 scoring.

    BM25 in one sentence: a chunk scores higher when it contains the question's words,
    especially RARE words (rare = more informative), without letting long chunks win
    just because they are long.
    """
    chunks = load_chunks()
    if not chunks:
        return []

    docs = [Counter(tokenize(c["text"])) for c in chunks]      # word counts per chunk
    lengths = [sum(d.values()) or 1 for d in docs]
    avg_len = sum(lengths) / len(lengths)
    n_docs = len(docs)
    query_terms = set(tokenize(query))

    k1, b = 1.5, 0.75   # standard BM25 knobs; fine as-is
    scored = []
    for i, doc in enumerate(docs):
        score = 0.0
        for term in query_terms:
            tf = doc.get(term, 0)
            if tf == 0:
                continue
            df = sum(1 for d in docs if term in d)                    # chunks containing the term
            idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))      # rarer term -> bigger weight
            score += idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * lengths[i] / avg_len))
        scored.append((score, i))

    scored.sort(reverse=True)
    best = [chunks[i] for score, i in scored[:top_k] if score > 0]

    # Nothing matched (e.g. "hello")? Fall back to the first chunks, usually the overview.
    return best or chunks[:top_k]
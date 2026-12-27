"""Offline TF-IDF RAG retriever over data/faq.md.

No API key or external vector DB required. Keeps the ``answer(question)``
interface expected by ``app/graph.py``.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

FAQ_PATH = Path(__file__).resolve().parent.parent / "data" / "faq.md"

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "how", "i", "if", "in", "is", "it", "me", "much", "my",
        "of", "on", "or", "the", "this", "to", "what", "when", "where", "will",
        "with", "you", "your",
    }
)

# Small Hinglish/English alias map so common repair-call terms match FAQ chunks.
_ALIASES = {
    "cost": "cost",
    "price": "cost",
    "charge": "charge",
    "charges": "charge",
    "fee": "charge",
    "fees": "charge",
    "kharcha": "cost",
    "kitna": "cost",
    "kitne": "cost",
    "paisa": "cost",
    "paise": "cost",
    "rupee": "rs",
    "rupees": "rs",
    "repair": "repair",
    "inspection": "inspection",
    "visit": "visit",
    "visits": "visit",
    "time": "slot",
    "timing": "slot",
    "timings": "slot",
    "hours": "slot",
    "slot": "slot",
    "slots": "slot",
    "samay": "slot",
    "kab": "slot",
    "cancel": "cancel",
    "cancelling": "cancel",
    "cancelled": "cancel",
    "reschedule": "reschedule",
    "rescheduling": "reschedule",
    "shift": "reschedule",
    "move": "reschedule",
    "badal": "reschedule",
    "burning": "burning",
    "smoke": "burning",
    "spark": "sparks",
    "sparks": "sparks",
    "safety": "safety",
    "stop": "stop",
}


def load_chunks(path: Path | str = FAQ_PATH) -> list[str]:
    """Read FAQ markdown and return one clean string per bullet/fact line."""
    text = Path(path).read_text(encoding="utf-8")
    chunks: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        if line:
            chunks.append(line)
    return chunks


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens with stopword removal and light aliasing."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    out: list[str] = []
    for w in words:
        if w in _STOPWORDS:
            continue
        out.append(_ALIASES.get(w, w))
    return out


def _tfidf_vectors(docs: list[list[str]]) -> tuple[list[dict[str, float]], dict[str, float]]:
    n_docs = len(docs)
    df: Counter[str] = Counter()
    for tokens in docs:
        for term in set(tokens):
            df[term] += 1
    idf = {term: math.log((1 + n_docs) / (1 + count)) + 1.0 for term, count in df.items()}
    vectors: list[dict[str, float]] = []
    for tokens in docs:
        counts = Counter(tokens)
        vec = {term: (freq / max(len(tokens), 1)) * idf[term] for term, freq in counts.items()}
        vectors.append(vec)
    return vectors, idf


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(val * b.get(term, 0.0) for term, val in a.items())
    if dot == 0.0:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def retrieve(
    question: str,
    k: int = 2,
    chunks: list[str] | None = None,
) -> list[tuple[str, float]]:
    """Return top-``k`` ``(chunk, score)`` pairs for ``question`` using TF-IDF cosine."""
    faq_chunks = load_chunks() if chunks is None else list(chunks)
    if not faq_chunks or k <= 0:
        return []
    q_tokens = tokenize(question)
    if not q_tokens:
        return []

    doc_tokens = [tokenize(c) for c in faq_chunks]
    doc_vecs, idf = _tfidf_vectors(doc_tokens)
    q_counts = Counter(q_tokens)
    q_vec = {
        term: (freq / len(q_tokens)) * idf.get(term, 0.0)
        for term, freq in q_counts.items()
        if term in idf
    }
    scored = [(chunk, _cosine(q_vec, vec)) for chunk, vec in zip(faq_chunks, doc_vecs)]
    scored = [(c, s) for c, s in scored if s > 0.0]
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:k]


def answer(question: str) -> str:
    """Answer a customer question strictly from ``data/faq.md`` chunks.

    Always preserves the safety rule that the exact repair cost is only known
    after inspection, and falls back to human follow-up when nothing matches.
    """
    hits = retrieve(question, k=2)
    if not hits:
        return (
            "I don't have that exact detail in the FAQ; "
            "a team member will follow up."
        )

    parts = [chunk for chunk, _ in hits]
    # Keep the cost rule explicit whenever the question asks about cost/charges.
    q_tokens = set(tokenize(question))
    if q_tokens & {"cost", "charge", "inspection"}:
        for chunk in load_chunks():
            if ("299" in chunk or "after inspection" in chunk.lower()) and chunk not in parts:
                parts.append(chunk)
        return " ".join(parts) + " A team member will follow up."

    return " ".join(parts)

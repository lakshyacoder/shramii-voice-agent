"""LangChain RAG retriever over data/faq.md (offline TF-IDF).

Uses ``langchain_core`` ``Document`` and ``BaseRetriever`` so retrieval works
through the standard LangChain ``.invoke(query)`` interface with zero API keys
or external vector DB required. Keeps the ``answer(question)`` interface
expected by ``app/graph.py``.
"""

from __future__ import annotations

import logging
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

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


def load_documents(path: Path | str = FAQ_PATH) -> list[Document]:
    """Read FAQ markdown and return one LangChain ``Document`` per fact line."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    docs: list[Document] = []
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        if line:
            docs.append(
                Document(
                    page_content=line,
                    metadata={"source": str(p.name), "line": line_no},
                )
            )
    return docs


def load_chunks(path: Path | str = FAQ_PATH) -> list[str]:
    """Read FAQ markdown and return one clean string per bullet/fact line."""
    return [doc.page_content for doc in load_documents(path)]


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


class FaqRetriever(BaseRetriever):
    """Offline LangChain ``BaseRetriever`` using TF-IDF cosine similarity."""

    documents: list[Document]
    k: int = 2
    min_score: float = 0.0

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun | None = None,
        **kwargs: Any,
    ) -> list[Document]:
        if not self.documents or self.k <= 0:
            return []
        q_tokens = tokenize(query)
        if not q_tokens:
            return []

        doc_tokens = [tokenize(doc.page_content) for doc in self.documents]
        doc_vecs, idf = _tfidf_vectors(doc_tokens)
        q_counts = Counter(q_tokens)
        q_vec = {
            term: (freq / len(q_tokens)) * idf.get(term, 0.0)
            for term, freq in q_counts.items()
            if term in idf
        }
        scored: list[tuple[Document, float]] = []
        for doc, vec in zip(self.documents, doc_vecs):
            score = _cosine(q_vec, vec)
            if score > self.min_score:
                scored.append((doc, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return [
            Document(
                page_content=doc.page_content,
                metadata={**doc.metadata, "score": round(score, 4)},
            )
            for doc, score in scored[: self.k]
        ]


def get_retriever(k: int = 2, path: Path | str = FAQ_PATH) -> FaqRetriever:
    """Build a LangChain ``FaqRetriever`` over ``data/faq.md``."""
    return FaqRetriever(documents=load_documents(path), k=k)


def retrieve(
    question: str,
    k: int = 2,
    chunks: list[str] | None = None,
) -> list[tuple[str, float]]:
    """Return top-``k`` ``(chunk, score)`` pairs via LangChain ``BaseRetriever``."""
    docs = (
        load_documents()
        if chunks is None
        else [Document(page_content=c, metadata={"source": "memory"}) for c in chunks]
    )
    retriever = FaqRetriever(documents=docs, k=k)
    hits = retriever.invoke(question)
    return [(doc.page_content, float(doc.metadata.get("score", 0.0))) for doc in hits]


NOT_FOUND = "I don't have that exact detail in the FAQ; a team member will follow up."

GROUNDED_PROMPT = (
    "Answer the customer's question using only the FAQ below, in one or two sentences, "
    "in the customer's language. Never estimate a final repair cost. "
    "If the FAQ does not answer the question, reply with exactly NOT_FOUND."
)


def _generate(question: str, context: str, api_key: str) -> str:
    """RAG generation step: the model sees only the retrieved FAQ lines."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    model = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                                   google_api_key=api_key, timeout=20, max_retries=1)
    reply = model.invoke([("system", GROUNDED_PROMPT + "\n\nFAQ:\n" + context), ("human", question)])
    return str(reply.text).strip()


def answer(question: str) -> str:
    """Answer a customer question strictly from ``data/faq.md`` via LangChain.

    Always preserves the safety rule that the exact repair cost is only known
    after inspection, and hands off to a human when nothing in the FAQ matches.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    hits = get_retriever(k=4 if api_key else 2).invoke(question)
    if api_key and hits:
        try:
            text = _generate(question, "\n".join(doc.page_content for doc in hits), api_key)
            return NOT_FOUND if not text or "NOT_FOUND" in text else text
        except Exception as error:
            logging.getLogger(__name__).warning("FAQ generation failed (%s)", type(error).__name__)
            return NOT_FOUND
    if not hits:
        return (
            "I don't have that exact detail in the FAQ; "
            "a team member will follow up."
        )

    parts = [doc.page_content for doc in hits]
    # Keep the cost rule explicit whenever the question asks about cost/charges.
    q_tokens = set(tokenize(question))
    if q_tokens & {"cost", "charge", "inspection"}:
        for doc in load_documents():
            if ("299" in doc.page_content or "after inspection" in doc.page_content.lower()) and doc.page_content not in parts:
                parts.append(doc.page_content)
        return " ".join(parts) + " A team member will follow up."

    return " ".join(parts)

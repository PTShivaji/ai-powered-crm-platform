"""Lightweight FAQ knowledge base: chunking + BM25 lexical retrieval.

Retrieval is pure Python so it works without an embedding provider. Embedding-based
(vector) retrieval is listed as a future enhancement in the README.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import FaqChunk, FaqDocument

MAX_CHUNK_CHARS = 900
MIN_RELEVANCE = 0.5  # BM25 score below which a passage is treated as not relevant

_STOPWORDS = set(
    """a an and are as at be by can do does for from how i if in is it its me my of on or our
    the this to was we what when where which who why will with you your about into than then
    there these those have has had not no yes so any all also may should would could""".split()
)
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    tokens = []
    for tok in _TOKEN_RE.findall(text.lower()):
        if tok in _STOPWORDS or len(tok) < 2:
            continue
        # very light stemming so "invoices" matches "invoice"
        if len(tok) > 4 and tok.endswith("ies"):
            tok = tok[:-3] + "y"
        elif len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]
        tokens.append(tok)
    return tokens


def chunk_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split on blank lines (FAQ entries / paragraphs), merging small ones and splitting large ones."""
    text = text.replace("\r\n", "\n").strip()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            sentences = re.split(r"(?<=[.!?])\s+", para)
            buf = ""
            for s in sentences:
                if buf and len(buf) + len(s) + 1 > max_chars:
                    chunks.append(buf)
                    buf = s
                else:
                    buf = f"{buf} {s}".strip()
            if buf:
                chunks.append(buf)
            continue
        # Keep a heading / question together with its answer.
        if current and len(current) + len(para) + 2 > max_chars:
            chunks.append(current)
            current = para
        elif current and not _is_heading(current):
            chunks.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}".strip()
    if current:
        chunks.append(current)
    return chunks


def _is_heading(text: str) -> bool:
    return len(text) < 120 and (text.startswith("#") or text.rstrip().endswith("?") or text.lower().startswith("q:"))


def create_document(db: Session, title: str, content: str, filename: str | None, user_id: int | None) -> FaqDocument:
    doc = FaqDocument(title=title.strip(), content=content, filename=filename, uploaded_by_id=user_id)
    doc.chunks = [FaqChunk(chunk_index=i, content=c) for i, c in enumerate(chunk_text(content))]
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@dataclass
class RetrievedChunk:
    document_id: int
    document_title: str
    chunk_index: int
    content: str
    score: float


def search(db: Session, query: str, top_k: int = 3) -> list[RetrievedChunk]:
    q_terms = set(tokenize(query))
    if not q_terms:
        return []
    chunks = db.scalars(select(FaqChunk).options(joinedload(FaqChunk.document))).all()
    if not chunks:
        return []

    docs_tokens = [tokenize(c.content) for c in chunks]
    n = len(docs_tokens)
    avgdl = sum(len(t) for t in docs_tokens) / n or 1.0
    df = Counter()
    for toks in docs_tokens:
        df.update(set(toks))

    k1, b = 1.5, 0.75
    scored: list[RetrievedChunk] = []
    for chunk, toks in zip(chunks, docs_tokens, strict=True):
        tf = Counter(toks)
        dl = len(toks) or 1
        score = 0.0
        for term in q_terms:
            if term not in tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * tf[term] * (k1 + 1) / (tf[term] + k1 * (1 - b + b * dl / avgdl))
        if score >= MIN_RELEVANCE:
            scored.append(
                RetrievedChunk(chunk.document_id, chunk.document.title, chunk.chunk_index, chunk.content, round(score, 3))
            )
    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[:top_k]

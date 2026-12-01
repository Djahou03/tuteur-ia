"""Recherche des passages utiles à une question.

Deux temps : la recherche vectorielle rapporte les passages les plus proches
de la question, puis un reranker les reclasse quand il est activé.
"""

from dataclasses import dataclass

import numpy as np

from app.config import settings
from app.db import get_conn
from app.embeddings import get_embedder
from app.retrieval.reranker import get_reranker


@dataclass
class RetrievedChunk:
    chunk_id: int
    document_id: int
    title: str
    subject: str
    page: int
    content: str
    score: float  # similarité cosinus, ou score du reranker s'il a servi : plus c'est haut, mieux c'est


# <=> est l'opérateur de distance cosinus de pgvector ; 1 - distance donne la similarité.
# Le tri porte sur la distance elle-même pour que l'index HNSW soit utilisé.
SEARCH_SQL = """
SELECT c.id, d.id, d.title, d.subject, c.page, c.content,
       1 - (c.embedding <=> %(query)s) AS score
FROM chunks c
JOIN documents d ON d.id = c.document_id
WHERE d.status = 'ready'
  AND (%(subject)s::text IS NULL OR d.subject = %(subject)s)
ORDER BY c.embedding <=> %(query)s
LIMIT %(k)s
"""


def vector_search(question: str, subject: str | None, k: int) -> list[RetrievedChunk]:
    query = np.array(get_embedder().embed_query(question), dtype=np.float32)
    with get_conn() as conn:
        rows = conn.execute(SEARCH_SQL, {"query": query, "subject": subject, "k": k}).fetchall()
    return [RetrievedChunk(*row) for row in rows]


def rerank(question: str, chunks: list[RetrievedChunk], k: int) -> list[RetrievedChunk]:
    reranker = get_reranker()
    if reranker is None or not chunks:
        return chunks[:k]
    for chunk, score in zip(chunks, reranker.scores(question, [c.content for c in chunks]), strict=True):
        chunk.score = float(score)
    return sorted(chunks, key=lambda c: c.score, reverse=True)[:k]


def search(question: str, subject: str | None = None, k: int | None = None) -> list[RetrievedChunk]:
    k = k or settings.top_k
    # Le reranker ne peut remonter que ce qu'on lui donne : on lui fournit plus de candidats que k
    n_candidates = max(k, settings.rerank_candidates) if get_reranker() else k
    return rerank(question, vector_search(question, subject, n_candidates), k)


def list_subjects() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT subject FROM documents WHERE status = 'ready' ORDER BY subject"
        ).fetchall()
    return [row[0] for row in rows]

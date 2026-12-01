"""Indexation d'un PDF : extraction, découpage, embeddings, écriture en base."""

import logging
from pathlib import Path

import numpy as np

from app.config import settings
from app.db import get_conn
from app.embeddings import get_embedder
from app.ingestion.chunker import chunk_document
from app.ingestion.cleaner import clean_pages
from app.ingestion.parser import extract_pages

log = logging.getLogger(__name__)


def create_document(subject: str, title: str, filename: str) -> int:
    with get_conn() as conn:
        row = conn.execute(
            "INSERT INTO documents (subject, title, filename) VALUES (%s, %s, %s) RETURNING id",
            (subject, title, filename),
        ).fetchone()
    return row[0]


def ingest_document(document_id: int, pdf_path: Path) -> int:
    """Indexe un PDF déjà présent dans `documents` et renvoie le nombre de passages.

    En cas d'échec, le document passe au statut `error` avec le message,
    puis l'exception est relancée.
    """
    try:
        pages = extract_pages(pdf_path)
        if not any(page.text.strip() for page in pages):
            raise ValueError("Aucun texte extractible : PDF scanné ? (OCR pas encore géré)")

        chunks = chunk_document(clean_pages(pages), settings.chunk_max_chars,
                                settings.chunk_overlap_chars, settings.chunk_min_words)
        if not chunks:
            raise ValueError("Aucun passage exploitable après nettoyage")
        vectors = get_embedder().embed_documents([c.content for c in chunks])

        with get_conn() as conn:
            # Une réindexation repart de zéro plutôt que d'empiler des doublons
            conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO chunks (document_id, page, chunk_index, content, embedding) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    [(document_id, c.page, c.index, c.content, np.array(v, dtype=np.float32))
                     for c, v in zip(chunks, vectors, strict=True)],
                )
            conn.execute(
                "UPDATE documents SET status = 'ready', n_pages = %s, error = NULL WHERE id = %s",
                (len(pages), document_id),
            )
        log.info("Document %s indexé : %s pages, %s passages", document_id, len(pages), len(chunks))
        return len(chunks)

    except Exception as exc:
        with get_conn() as conn:
            conn.execute("UPDATE documents SET status = 'error', error = %s WHERE id = %s",
                         (str(exc), document_id))
        raise


def ingest_file(pdf_path: Path, subject: str, title: str | None = None) -> tuple[int, int]:
    """Enregistre puis indexe un PDF ; renvoie (id du document, nombre de passages)."""
    document_id = create_document(subject, title or pdf_path.stem, str(pdf_path))
    return document_id, ingest_document(document_id, pdf_path)

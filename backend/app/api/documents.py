"""Routes liées aux cours : import, liste, matières."""

import logging
import re
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile

from app.config import settings
from app.db import get_conn
from app.ingestion.pipeline import create_document, ingest_document
from app.retrieval.vector import list_subjects

router = APIRouter(tags=["documents"])
log = logging.getLogger(__name__)


def _safe_name(name: str) -> str:
    # Path(...).name écarte tout chemin du type "../../" glissé dans le nom
    return re.sub(r"[^\w.\-]", "_", Path(name).name)


def _ingest_in_background(document_id: int, path: Path) -> None:
    try:
        ingest_document(document_id, path)
    except Exception:
        # Le statut "error" est déjà en base ; ici on garde juste la trace complète dans les logs
        log.exception("Échec de l'indexation du document %s", document_id)


@router.post("/documents", status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    subject: str = Form(..., min_length=1),
    title: str | None = Form(None),
):
    """Enregistre le PDF et rend la main tout de suite ; l'indexation suit en arrière-plan.

    Le statut (pending, ready, error) se consulte ensuite sur GET /documents.
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Seuls les fichiers PDF sont acceptés.")

    folder = settings.data_dir / _safe_name(subject)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / _safe_name(file.filename)
    path.write_bytes(await file.read())

    # Même fichier réimporté : l'ancienne version et ses passages disparaissent (cascade)
    with get_conn() as conn:
        conn.execute("DELETE FROM documents WHERE filename = %s", (str(path),))

    document_id = create_document(subject, title or Path(file.filename).stem, str(path))
    background_tasks.add_task(_ingest_in_background, document_id, path)
    return {"id": document_id, "status": "pending"}


@router.get("/documents")
def list_documents():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT d.id, d.subject, d.title, d.n_pages, d.status, d.error, count(c.id) "
            "FROM documents d LEFT JOIN chunks c ON c.document_id = d.id "
            "GROUP BY d.id ORDER BY d.subject, d.title"
        ).fetchall()
    keys = ["id", "subject", "title", "n_pages", "status", "error", "n_chunks"]
    return [dict(zip(keys, row, strict=True)) for row in rows]


@router.get("/documents/{document_id}")
def get_document(document_id: int):
    documents = [d for d in list_documents() if d["id"] == document_id]
    if not documents:
        raise HTTPException(404, "Document introuvable.")
    return documents[0]


@router.get("/subjects")
def subjects() -> list[str]:
    return list_subjects()

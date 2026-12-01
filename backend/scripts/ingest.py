"""Indexe les PDF rangés dans data/raw/<matiere>/*.pdf.

    python -m scripts.ingest            # seulement les PDF pas encore indexés
    python -m scripts.ingest --reset    # base vidée puis tout réindexé
"""

import argparse
import sys

from app.config import settings
from app.db import get_conn, init_db
from app.ingestion.pipeline import ingest_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexe les cours PDF.")
    parser.add_argument("--reset", action="store_true", help="vide la base avant d'indexer")
    args = parser.parse_args()

    init_db()
    with get_conn() as conn:
        if args.reset:
            conn.execute("TRUNCATE documents, chunks RESTART IDENTITY")
        already_indexed = {row[0] for row in conn.execute(
            "SELECT filename FROM documents WHERE status = 'ready'").fetchall()}

    # Le nom du dossier parent sert de matière
    pdfs = sorted(settings.data_dir.glob("*/*.pdf"))
    if not pdfs:
        sys.exit(f"Aucun PDF trouvé dans {settings.data_dir.resolve()}/<matiere>/")

    for pdf in pdfs:
        if str(pdf) in already_indexed:
            print(f"déjà indexé  {pdf.parent.name}/{pdf.name}")
            continue
        # Un PDF en échec n'empêche pas d'indexer les suivants
        try:
            document_id, n_chunks = ingest_file(pdf, subject=pdf.parent.name)
            print(f"indexé       {pdf.parent.name}/{pdf.name}  (document {document_id}, {n_chunks} passages)")
        except Exception as exc:
            print(f"ERREUR       {pdf.parent.name}/{pdf.name} : {exc}")


if __name__ == "__main__":
    main()

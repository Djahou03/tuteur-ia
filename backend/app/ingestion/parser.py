"""Extraction du texte d'un PDF, page par page."""

from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass
class Page:
    number: int  # commence à 1, comme dans un lecteur PDF
    text: str


def extract_pages(pdf_path: Path) -> list[Page]:
    # Une page scannée ressort vide : il n'y a pas de couche texte à lire.
    with pymupdf.open(pdf_path) as doc:
        return [Page(i + 1, page.get_text("text")) for i, page in enumerate(doc)]

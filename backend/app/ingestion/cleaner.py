"""Nettoyage des pages avant découpage.

Les supports de cours répètent les mêmes lignes sur chaque slide (nom de
l'université, titre du chapitre, numéro de page) et contiennent des slides
presque vides (lien Wooclap, titre de section). Ces lignes n'apportent rien
à la recherche et finissent par ressembler à toutes les questions à la fois :
elles prennent alors la place des pages qui contiennent vraiment la réponse.
"""

import re
from collections import Counter

from app.ingestion.parser import Page

# Lignes sans contenu de cours, quelle que soit leur fréquence
NOISE_PATTERNS = [
    re.compile(r"^\d{1,3}$"),  # numéro de slide seul
    re.compile(r"^https?://\S+$"),  # lien isolé (Wooclap, Moodle...)
    re.compile(r"^(back to )?wooclap$", re.IGNORECASE),
]


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines()]


def repeated_lines(pages: list[Page], min_ratio: float = 0.5) -> set[str]:
    """Lignes présentes sur au moins min_ratio des pages : en-têtes et pieds de page."""
    if len(pages) < 4:  # trop peu de pages pour distinguer un en-tête d'un contenu
        return set()
    counts = Counter(line for page in pages for line in set(_lines(page.text)) if line)
    threshold = min_ratio * len(pages)
    return {line for line, n in counts.items() if n >= threshold}


def clean_pages(pages: list[Page]) -> list[Page]:
    """Retire en-têtes répétés et lignes parasites, sans toucher à la structure en paragraphes."""
    repeated = repeated_lines(pages)
    cleaned = []
    for page in pages:
        kept = [
            line for line in _lines(page.text)
            if line not in repeated and not any(p.match(line) for p in NOISE_PATTERNS)
        ]
        cleaned.append(Page(page.number, "\n".join(kept)))
    return cleaned

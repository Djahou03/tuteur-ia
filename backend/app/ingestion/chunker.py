"""Découpage des pages en passages (chunks).

Un passage ne déborde jamais sur la page suivante : c'est ce qui permet de citer
une page précise. La coupe se fait de préférence entre paragraphes, à défaut entre
phrases, et entre mots en dernier recours. Deux passages voisins se recouvrent un peu,
pour qu'une idée à cheval sur la coupure reste lisible dans au moins l'un des deux.
"""

import re
from dataclasses import dataclass

from app.ingestion.parser import Page


@dataclass
class Chunk:
    page: int
    index: int  # ordre dans le document, toutes pages confondues
    content: str


def clean(text: str) -> str:
    text = text.replace("­", "")  # tirets conditionnels invisibles laissés par certains PDF
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # recolle les mots coupés en fin de ligne
    return text


def split_paragraphs(text: str) -> list[str]:
    paragraphs = re.split(r"\n\s*\n", clean(text))
    return [re.sub(r"\s+", " ", p).strip() for p in paragraphs if p.strip()]


def _split_long(text: str, max_chars: int) -> list[str]:
    """Morceaux de phrases (ou de mots, pour une phrase hors norme) d'au plus max_chars."""
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.!?;:])\s+", text):
        if len(sentence) <= max_chars:
            pieces.append(sentence)
            continue
        current = ""
        for word in sentence.split():
            if current and len(current) + 1 + len(word) > max_chars:
                pieces.append(current)
                current = word
            else:
                current = f"{current} {word}".strip()
        if current:
            pieces.append(current)
    return pieces


def chunk_text(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    units: list[str] = []
    for paragraph in split_paragraphs(text):
        units.extend(_split_long(paragraph, max_chars) if len(paragraph) > max_chars else [paragraph])

    chunks: list[str] = []
    current: list[str] = []
    for unit in units:
        if current and len(" ".join(current + [unit])) > max_chars:
            chunks.append(" ".join(current))
            # Le passage suivant repart avec la fin du précédent, dans la limite d'overlap_chars
            overlap: list[str] = []
            for previous in reversed(current):
                if len(" ".join([previous] + overlap)) > overlap_chars:
                    break
                overlap.insert(0, previous)
            # Si l'overlap ne laisse plus la place à la nouvelle unité, on s'en passe
            current = overlap if len(" ".join(overlap + [unit])) <= max_chars else []
        current.append(unit)
    if current:
        chunks.append(" ".join(current))
    return chunks


def _fingerprint(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def chunk_document(pages: list[Page], max_chars: int, overlap_chars: int,
                   min_words: int = 0) -> list[Chunk]:
    """Passages de toutes les pages, sans les passages trop courts ni les copies.

    Un passage très court (titre de section seul, slide de transition) ne permet
    de répondre à aucune question, mais il remonte souvent en tête de la recherche.
    Le seuil compte des mots plutôt que des caractères : une courte liste à puces
    (« Planning, Reviewing, Closure ») reste utile et doit être gardée.

    Les supports de cours répètent parfois une slide à l'identique (sommaire repris
    entre deux chapitres, animation découpée en plusieurs pages). Seule la première
    occurrence est gardée : sinon les copies occupent à elles seules toutes les places
    des résultats.
    """
    chunks: list[Chunk] = []
    seen: set[str] = set()
    for page in pages:
        for content in chunk_text(page.text, max_chars, overlap_chars):
            fingerprint = _fingerprint(content)
            if len(fingerprint.split()) < min_words or fingerprint in seen:
                continue
            seen.add(fingerprint)
            chunks.append(Chunk(page=page.number, index=len(chunks), content=content))
    return chunks

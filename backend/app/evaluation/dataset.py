"""Chargement du jeu de questions d'évaluation (format JSONL : un objet JSON par ligne).

Question portant sur les cours :
{"id": "dl-001", "question": "À quoi sert le taux d'apprentissage ?", "subject": "deep_learning",
 "expected_answer": "Il fixe la taille du pas de la descente de gradient.",
 "expected_sources": [{"title": "chapitre2", "page": 4}]}

Question hors cours, à laquelle le tuteur est censé refuser de répondre :
{"id": "hors-001", "question": "Qui a gagné la Coupe du monde 2018 ?", "in_corpus": false}
"""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator


class ExpectedSource(BaseModel):
    title: str  # nom du PDF sans l'extension
    page: int


class EvalItem(BaseModel):
    # Les champs en plus (lang, a_verifier...) sont acceptés et ignorés
    model_config = ConfigDict(extra="ignore")

    id: str
    question: str
    subject: str | None = None
    in_corpus: bool = True
    expected_answer: str | None = None
    expected_sources: list[ExpectedSource] = []

    @model_validator(mode="after")
    def check_expected(self):
        if self.in_corpus and not self.expected_sources:
            raise ValueError("une question du corpus doit avoir au moins une source attendue")
        if self.in_corpus and not self.expected_answer:
            raise ValueError("une question du corpus doit avoir une réponse attendue")
        return self


def load_dataset(path: Path) -> list[EvalItem]:
    """Lit et valide le fichier ; une erreur indique la ligne fautive."""
    items: list[EvalItem] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = EvalItem.model_validate(json.loads(line))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise ValueError(f"{path.name}, ligne {number} : {exc}") from exc
        if item.id in seen:
            raise ValueError(f"{path.name}, ligne {number} : identifiant en double « {item.id} »")
        seen.add(item.id)
        items.append(item)
    return items

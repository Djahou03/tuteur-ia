"""Reclassement des passages trouvés par la recherche vectorielle.

La recherche vectorielle compare deux vecteurs calculés séparément : un pour la
question, un pour le passage. Elle est rapide, mais elle juge sur un résumé.
Un cross-encoder lit la question et le passage ensemble et donne un score de
pertinence plus fin. Il est trop lent pour parcourir toute la base, d'où le
fonctionnement en deux temps : la recherche vectorielle propose une vingtaine
de candidats, le cross-encoder choisit les meilleurs parmi eux.
"""

from functools import lru_cache
from typing import Protocol

from app.config import settings


class Reranker(Protocol):
    def scores(self, question: str, passages: list[str]) -> list[float]: ...


class CrossEncoderReranker:
    def __init__(self, model_name: str):
        # Import tardif, pour la même raison que dans embeddings.py
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model_name, max_length=512)

    def scores(self, question: str, passages: list[str]) -> list[float]:
        return self.model.predict([(question, p) for p in passages], show_progress_bar=False).tolist()


@lru_cache
def get_reranker() -> Reranker | None:
    """Le reranker configuré, ou None quand le reclassement est désactivé."""
    if settings.reranker_provider == "none":
        return None
    return CrossEncoderReranker(settings.reranker_model)

"""Conversion des textes en vecteurs (embeddings)."""

import hashlib
import math
import re
from functools import lru_cache
from typing import Protocol

from app.config import settings


class Embedder(Protocol):
    dim: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class LocalEmbedder:
    """Modèle sentence-transformers exécuté en local, sans clé d'API.

    Les modèles e5 ont été entraînés avec les préfixes « passage: » (documents)
    et « query: » (questions) ; sans eux, la qualité de recherche baisse nettement.
    """

    def __init__(self, model_name: str, dim: int):
        # Import tardif : torch met plusieurs secondes à se charger,
        # inutile de le payer quand on tourne avec le FakeEmbedder.
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        self.dim = self.model.get_sentence_embedding_dimension()
        if self.dim != dim:
            raise ValueError(f"Le modèle {model_name} produit des vecteurs de taille {self.dim}, "
                             f"incompatible avec EMBEDDING_DIM={dim}. La valeur doit correspondre, "
                             f"et la base être recréée après un changement de taille.")
        self.is_e5 = "e5" in model_name.lower()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        prefix = "passage: " if self.is_e5 else ""
        # Vecteurs normalisés : la similarité cosinus revient alors à un produit scalaire
        vectors = self.model.encode([prefix + t for t in texts], normalize_embeddings=True,
                                    batch_size=32, show_progress_bar=False)
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        prefix = "query: " if self.is_e5 else ""
        return self.model.encode(prefix + text, normalize_embeddings=True).tolist()


class FakeEmbedder:
    """Sac de mots haché, pour les tests et la CI.

    Deux textes sont proches s'ils partagent des mots, rien de plus : aucune notion
    de sens ni de langue. Les scores obtenus avec lui n'ont pas de valeur de mesure.
    """

    def __init__(self, dim: int):
        self.dim = dim

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for word in re.findall(r"\w+", text.lower()):
            if len(word) > 2:
                vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dim] += 1.0
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0:
            # Texte sans mot utile : un vecteur nul ferait planter le calcul du cosinus
            vector[0], norm = 1.0, 1.0
        return [x / norm for x in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


@lru_cache
def get_embedder() -> Embedder:
    # Mis en cache : le modèle n'est chargé qu'une fois par processus
    if settings.embedding_provider == "fake":
        return FakeEmbedder(settings.embedding_dim)
    return LocalEmbedder(settings.embedding_model, settings.embedding_dim)

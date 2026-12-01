"""Réglages de l'application, lus dans l'environnement ou dans le fichier .env."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://tuteur:tuteur@localhost:5432/tuteur"
    data_dir: Path = Path("../data/raw")
    frontend_dir: Path = Path("../frontend")

    # "fake" sert aux tests : pas de modèle à télécharger
    embedding_provider: Literal["local", "fake"] = "local"
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_dim: int = 384

    chunk_max_chars: int = 1000
    chunk_overlap_chars: int = 200
    # En dessous de ce nombre de mots, un passage n'est pas indexé (0 pour tout garder)
    chunk_min_words: int = 5
    top_k: int = 5

    # Reclassement des candidats par un cross-encoder multilingue ("none" pour s'en passer)
    reranker_provider: Literal["local", "none"] = "local"
    reranker_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    rerank_candidates: int = 20

    # Tout endpoint compatible OpenAI convient (Ollama, OpenAI, Mistral, Groq...)
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "qwen2.5:3b"
    llm_temperature: float = 0.1

    eval_dir: Path = Path("../data/eval")
    reports_dir: Path = Path("../evaluation/reports")
    # Laissés vides, ces champs reprennent la config du LLM principal.
    # Un juge plus solide que le modèle évalué donne des notes plus fiables.
    judge_base_url: str = ""
    judge_api_key: str = ""
    judge_model: str = ""


settings = Settings()

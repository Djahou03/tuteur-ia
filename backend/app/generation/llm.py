"""Appels au LLM, via n'importe quelle API compatible OpenAI (Ollama par défaut)."""

from collections.abc import Iterator
from functools import lru_cache

from openai import OpenAI

from app.config import settings
from app.generation.prompts import NO_ANSWER, SYSTEM_PROMPT, build_user_prompt
from app.retrieval.vector import RetrievedChunk


@lru_cache
def get_client() -> OpenAI:
    return OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)


def stream_answer(question: str, chunks: list[RetrievedChunk]) -> Iterator[str]:
    """Réponse renvoyée par morceaux, au fil de la génération."""
    if not chunks:
        # Base vide ou filtre de matière sans résultat : pas la peine de solliciter le modèle
        yield NO_ANSWER
        return

    stream = get_client().chat.completions.create(
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        stream=True,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(question, chunks)},
        ],
    )
    for event in stream:
        # Certains fournisseurs envoient des événements sans texte (début, fin, usage)
        if event.choices and event.choices[0].delta.content:
            yield event.choices[0].delta.content


def answer(question: str, chunks: list[RetrievedChunk]) -> str:
    return "".join(stream_answer(question, chunks))

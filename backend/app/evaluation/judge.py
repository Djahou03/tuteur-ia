"""LLM juge : note chaque réponse sur la fidélité aux extraits et la justesse."""

import json
import re
from dataclasses import dataclass
from functools import lru_cache

from openai import OpenAI

from app.config import settings
from app.retrieval.vector import RetrievedChunk

JUDGE_SYSTEM = """Tu es un évaluateur strict de réponses produites par un tuteur IA.
On te donne la question, les extraits de cours fournis au tuteur, la réponse attendue et la réponse du tuteur.

Évalue deux critères :
- "fidele" : true si TOUTES les affirmations de la réponse du tuteur sont appuyées par les extraits, false si
  elle ajoute une information absente des extraits (même vraie).
- "correcte" : true si la réponse du tuteur contient l'essentiel de la réponse attendue, sans la contredire.
  Une réponse plus détaillée reste correcte ; une réponse incomplète sur le point principal ne l'est pas.

Réponds UNIQUEMENT avec un objet JSON :
{"fidele": true ou false, "correcte": true ou false, "justification": "une phrase"}"""


@dataclass
class Verdict:
    faithful: bool
    correct: bool
    reason: str


@lru_cache
def _client() -> OpenAI:
    return OpenAI(base_url=settings.judge_base_url or settings.llm_base_url,
                  api_key=settings.judge_api_key or settings.llm_api_key)


def judge_model() -> str:
    return settings.judge_model or settings.llm_model


def parse_json(text: str) -> dict:
    """Récupère l'objet JSON d'une réponse de LLM.

    Les petits modèles l'entourent volontiers de texte ou de balises ```json,
    d'où le repli sur une recherche du premier bloc entre accolades.
    """
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise ValueError(f"pas de JSON dans la réponse du modèle : {text[:200]}") from exc
        return json.loads(match.group(0))


def _as_bool(value) -> bool:
    # Un modèle répond parfois "true" en texte, voire "vrai"
    if isinstance(value, str):
        return value.strip().lower() in {"true", "vrai", "oui", "yes"}
    return bool(value)


def judge(question: str, expected_answer: str, answer: str, chunks: list[RetrievedChunk]) -> Verdict:
    extracts = "\n\n".join(f"[{i}] (page {c.page}) {c.content}" for i, c in enumerate(chunks, start=1))
    user = (f"Question : {question}\n\nExtraits fournis au tuteur :\n{extracts}\n\n"
            f"Réponse attendue : {expected_answer}\n\nRéponse du tuteur : {answer}")
    completion = _client().chat.completions.create(
        model=judge_model(),
        temperature=0,  # notes reproductibles d'une exécution à l'autre
        messages=[{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": user}],
    )
    data = parse_json(completion.choices[0].message.content or "")
    return Verdict(faithful=_as_bool(data.get("fidele")), correct=_as_bool(data.get("correcte")),
                   reason=str(data.get("justification", "")))

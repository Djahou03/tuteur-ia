"""Métriques d'évaluation, calculées à partir des résultats question par question."""

import math
import re
from dataclasses import dataclass, field

from app.evaluation.dataset import ExpectedSource
from app.generation.prompts import NO_ANSWER


@dataclass
class ItemResult:
    id: str
    question: str
    in_corpus: bool
    retrieved: list[tuple[str, int]]  # (titre, page) des passages trouvés, dans l'ordre
    hit_rank: int | None = None  # rang de la première bonne page, None si elle n'est pas remontée
    answer: str | None = None
    refused: bool | None = None
    cited: bool | None = None
    faithful: bool | None = None  # rien d'affirmé en dehors des passages fournis
    correct: bool | None = None  # conforme à la réponse attendue
    judge_reason: str | None = None
    retrieval_s: float = 0.0
    answer_s: float | None = None
    errors: list[str] = field(default_factory=list)


def first_hit_rank(retrieved: list[tuple[str, int]], expected: list[ExpectedSource]) -> int | None:
    """Rang (à partir de 1) du premier passage issu d'une des pages attendues."""
    wanted = {(e.title.casefold(), e.page) for e in expected}
    for rank, (title, page) in enumerate(retrieved, start=1):
        if (title.casefold(), page) in wanted:
            return rank
    return None


def is_refusal(answer: str) -> bool:
    # Le point final est retiré : le modèle le remplace parfois par une autre ponctuation
    return NO_ANSWER.casefold().rstrip(".") in answer.casefold()


def has_citation(answer: str) -> bool:
    return re.search(r"\[\d+\]", answer) is not None


def _rate(values: list[bool]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def _percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(p * len(ordered)) - 1)
    return round(ordered[index], 3)


def summarize(results: list[ItemResult], k: int) -> dict:
    inside = [r for r in results if r.in_corpus]
    outside = [r for r in results if not r.in_corpus]
    answered = [r for r in inside if r.answer is not None]

    # Les métriques de génération restent à None en mode --retrieval-only
    summary = {
        "n_questions": len(results),
        "n_in_corpus": len(inside),
        "n_out_of_corpus": len(outside),
        "k": k,
        f"recall_at_{k}": _rate([r.hit_rank is not None for r in inside]),
        # MRR : moyenne de 1/rang, une page jamais remontée compte pour 0
        "mrr": round(sum(1 / r.hit_rank for r in inside if r.hit_rank) / len(inside), 3) if inside else None,
        "retrieval_latency_p50_s": _percentile([r.retrieval_s for r in results], 0.5),
        "faithfulness": _rate([r.faithful for r in answered if r.faithful is not None]),
        "correctness": _rate([r.correct for r in answered if r.correct is not None]),
        # Un refus ne cite rien par nature : il est exclu du taux de citation
        "citation_rate": _rate([r.cited for r in answered if not r.refused]),
        "false_refusal_rate": _rate([r.refused for r in answered]),
        "refusal_accuracy": _rate([r.refused for r in outside if r.answer is not None]),
        "answer_latency_p50_s": _percentile([r.answer_s for r in results if r.answer_s is not None], 0.5),
        "answer_latency_p95_s": _percentile([r.answer_s for r in results if r.answer_s is not None], 0.95),
        "n_errors": sum(1 for r in results if r.errors),
    }
    return summary

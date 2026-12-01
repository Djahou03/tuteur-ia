"""Déroulé d'une évaluation et écriture du rapport (JSON détaillé + résumé Markdown)."""

import json
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.evaluation import judge as judge_module
from app.evaluation.dataset import EvalItem
from app.evaluation.metrics import ItemResult, first_hit_rank, has_citation, is_refusal, summarize
from app.generation.llm import answer
from app.retrieval.vector import search


def evaluate_item(item: EvalItem, k: int, generate: bool, use_judge: bool) -> ItemResult:
    start = time.perf_counter()
    chunks = search(item.question, item.subject, k=k)
    result = ItemResult(
        id=item.id, question=item.question, in_corpus=item.in_corpus,
        retrieved=[(c.title, c.page) for c in chunks],
        retrieval_s=round(time.perf_counter() - start, 3),
    )
    if item.in_corpus:
        result.hit_rank = first_hit_rank(result.retrieved, item.expected_sources)
    if not generate:
        return result

    # Une erreur sur une question est notée dans le rapport sans interrompre la série
    try:
        start = time.perf_counter()
        result.answer = answer(item.question, chunks)
        result.answer_s = round(time.perf_counter() - start, 3)
        result.refused = is_refusal(result.answer)
        result.cited = has_citation(result.answer)
    except Exception as exc:
        result.errors.append(f"génération : {exc}")
        return result

    if use_judge and item.in_corpus and not result.refused:
        try:
            verdict = judge_module.judge(item.question, item.expected_answer, result.answer, chunks)
            result.faithful, result.correct, result.judge_reason = verdict.faithful, verdict.correct, verdict.reason
        except Exception as exc:
            result.errors.append(f"juge : {exc}")
    elif use_judge and item.in_corpus and result.refused:
        # Un refus n'invente rien (fidèle) mais ne répond pas (incorrect) : pas besoin du juge
        result.faithful, result.correct = True, False
    return result


def run(items: list[EvalItem], k: int, generate: bool = True, use_judge: bool = True,
        progress=None) -> tuple[list[ItemResult], dict]:
    results = []
    for i, item in enumerate(items, start=1):
        results.append(evaluate_item(item, k, generate, use_judge))
        if progress:
            progress(i, len(items), results[-1])
    return results, summarize(results, k)


def _config(k: int, generate: bool, use_judge: bool) -> dict:
    # Gardé dans chaque rapport : sans la config, deux scores ne se comparent pas
    return {
        "k": k,
        "embedding_model": settings.embedding_model if settings.embedding_provider == "local" else "fake",
        "llm_model": settings.llm_model if generate else None,
        "judge_model": judge_module.judge_model() if generate and use_judge else None,
        "chunk_max_chars": settings.chunk_max_chars,
        "chunk_overlap_chars": settings.chunk_overlap_chars,
        "chunk_min_words": settings.chunk_min_words,
        "reranker": settings.reranker_model if settings.reranker_provider == "local" else None,
        "rerank_candidates": settings.rerank_candidates if settings.reranker_provider == "local" else None,
    }


def _markdown(tag: str, date: str, config: dict, summary: dict, results: list[ItemResult]) -> str:
    k = summary["k"]
    rows = [
        (f"Recall@{k}", summary[f"recall_at_{k}"], "la bonne page est dans les passages trouvés"),
        ("MRR", summary["mrr"], "moyenne de 1/rang de la bonne page (1 = toujours en tête, 0,5 = en moyenne 2e)"),
        ("Fidélité", summary["faithfulness"], "réponses sans information inventée"),
        ("Justesse", summary["correctness"], "réponses conformes à la réponse attendue"),
        ("Citations", summary["citation_rate"], "réponses qui citent au moins une source"),
        ("Refus à tort", summary["false_refusal_rate"], "questions du corpus refusées (plus bas = mieux)"),
        ("Refus justes", summary["refusal_accuracy"], "questions hors cours correctement refusées"),
    ]
    lines = [
        f"# Évaluation « {tag} » du {date}", "",
        f"{summary['n_questions']} questions ({summary['n_in_corpus']} dans le corpus, "
        f"{summary['n_out_of_corpus']} hors cours). Configuration : `{json.dumps(config, ensure_ascii=False)}`", "",
        "| Métrique | Valeur | Sens |", "|---|---|---|",
    ]
    for name, value, meaning in rows:
        shown = "–" if value is None else (f"{value:.3f}" if name == "MRR" else f"{value:.1%}")
        lines.append(f"| {name} | {shown} | {meaning} |")
    lines.append(f"| Latence recherche (médiane) | {summary['retrieval_latency_p50_s']} s | |")
    if summary["answer_latency_p50_s"] is not None:
        lines.append(f"| Latence réponse (médiane / p95) | {summary['answer_latency_p50_s']} s / "
                     f"{summary['answer_latency_p95_s']} s | |")

    # Les échecs listés en clair : c'est la partie la plus utile du rapport pour progresser
    misses = [r for r in results if r.in_corpus and r.hit_rank is None]
    wrong = [r for r in results if r.correct is False or r.faithful is False]
    if misses:
        lines += ["", "## Bonne page non retrouvée", ""]
        lines += [f"- `{r.id}` {r.question} → trouvé : {r.retrieved[:3]}" for r in misses]
    if wrong:
        lines += ["", "## Réponses jugées infidèles ou incorrectes", ""]
        lines += [f"- `{r.id}` {r.question} : {r.judge_reason or 'refus'}" for r in wrong]
    errors = [r for r in results if r.errors]
    if errors:
        lines += ["", "## Erreurs", ""] + [f"- `{r.id}` {'; '.join(r.errors)}" for r in errors]
    return "\n".join(lines) + "\n"


def save_report(tag: str, k: int, generate: bool, use_judge: bool, results: list[ItemResult],
                summary: dict, directory: Path | None = None) -> tuple[Path, Path]:
    directory = directory or settings.reports_dir
    directory.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    stem = f"{now:%Y-%m-%d_%H%M}_{tag}"  # la date en tête garde les rapports triés
    config = _config(k, generate, use_judge)
    report = {"tag": tag, "date": now.isoformat(timespec="seconds"), "config": config,
              "summary": summary, "results": [asdict(r) for r in results]}

    json_path = directory / f"{stem}.json"
    md_path = directory / f"{stem}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_markdown(tag, f"{now:%Y-%m-%d %H:%M}", config, summary, results), encoding="utf-8")
    return json_path, md_path

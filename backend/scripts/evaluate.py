"""Mesure la qualité du tuteur sur le jeu de questions.

    python -m scripts.evaluate --retrieval-only --tag v1-vectoriel   # recherche seule, rapide, sans LLM
    python -m scripts.evaluate --tag v1-vectoriel                    # recherche, réponse et juge
    python -m scripts.evaluate --limit 10                            # essai rapide sur 10 questions
    python -m scripts.evaluate --retrieval-only --no-rerank          # recherche vectorielle seule, sans reranker
    python -m scripts.evaluate --retrieval-only --candidates 10      # reranker sur 10 candidats au lieu de 20

Chaque exécution laisse un rapport dans evaluation/reports/ (JSON complet et résumé Markdown).
"""

import argparse
import sys
from pathlib import Path

from app.config import settings
from app.evaluation.dataset import load_dataset
from app.evaluation.runner import run, save_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Évalue le tuteur.")
    parser.add_argument("--dataset", type=Path, default=settings.eval_dir / "questions.jsonl")
    parser.add_argument("--k", type=int, default=settings.top_k, help="nombre de passages récupérés")
    parser.add_argument("--retrieval-only", action="store_true", help="mesure seulement la recherche")
    parser.add_argument("--no-judge", action="store_true", help="génère les réponses sans les noter")
    parser.add_argument("--limit", type=int, help="s'arrête aux N premières questions")
    parser.add_argument("--candidates", type=int, help="nombre de passages relus par le reranker")
    parser.add_argument("--no-rerank", action="store_true", help="désactive le reranker pour cette exécution")
    parser.add_argument("--tag", default="essai", help="nom de la version évaluée (ex. v1-vectoriel)")
    args = parser.parse_args()
    if args.no_rerank:
        settings.reranker_provider = "none"
    if args.candidates:
        settings.rerank_candidates = args.candidates

    if not args.dataset.exists():
        sys.exit(f"Jeu de questions introuvable : {args.dataset.resolve()}\n"
                 f"(un modèle de format existe : data/eval/questions.example.jsonl)")

    items = load_dataset(args.dataset)[: args.limit]
    generate = not args.retrieval_only
    use_judge = generate and not args.no_judge

    def progress(i, total, result):
        mark = "ok" if (result.hit_rank or not result.in_corpus) else "manqué"
        print(f"\r{i}/{total}  dernière question : {mark:<7}", end="", flush=True)

    results, summary = run(items, args.k, generate, use_judge, progress)
    json_path, md_path = save_report(args.tag, args.k, generate, use_judge, results, summary)

    print("\n")
    for key, value in summary.items():
        if value is not None:
            print(f"  {key:<26} {value}")
    print(f"\nRapport : {md_path}\nDétail  : {json_path}")


if __name__ == "__main__":
    main()

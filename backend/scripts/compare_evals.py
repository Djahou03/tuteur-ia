"""Tableau Markdown de tous les rapports d'évaluation, au format du README.

    python -m scripts.compare_evals
"""

import json

from app.config import settings

COLUMNS = [
    ("Recall@k", "recall_at", "pct"),
    ("MRR", "mrr", "num"),
    ("Fidélité", "faithfulness", "pct"),
    ("Justesse", "correctness", "pct"),
    ("Refus justes", "refusal_accuracy", "pct"),
    ("Latence p50", "answer_latency_p50_s", "sec"),
]


def cell(summary: dict, key: str, kind: str) -> str:
    if key == "recall_at":
        # La clé dépend du k utilisé lors de l'exécution (recall_at_5, recall_at_10...)
        key = f"recall_at_{summary['k']}"
    value = summary.get(key)
    if value is None:
        return "–"
    return {"pct": f"{value:.1%}", "num": f"{value:.3f}", "sec": f"{value} s"}[kind]


def main() -> None:
    reports = sorted(settings.reports_dir.glob("*.json"))
    if not reports:
        print(f"Aucun rapport dans {settings.reports_dir.resolve()}")
        return

    print("| Version | Date | Questions | " + " | ".join(c[0] for c in COLUMNS) + " |")
    print("|---|---|---|" + "---|" * len(COLUMNS))
    for path in reports:
        report = json.loads(path.read_text(encoding="utf-8"))
        s = report["summary"]
        cells = " | ".join(cell(s, key, kind) for _, key, kind in COLUMNS)
        print(f"| {report['tag']} | {report['date'][:10]} | {s['n_questions']} | {cells} |")


if __name__ == "__main__":
    main()

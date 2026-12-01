"""Évaluation complète sur une vraie base ; LLM et juge sont remplacés par des fonctions factices."""

import json
import os

import pymupdf
import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"),
                                reason="TEST_DATABASE_URL non défini")

PAGES = [
    "Un réseau de neurones est une suite de couches avec des poids et une fonction d'activation.",
    "La descente de gradient ajuste les poids pour diminuer la perte, dans la direction opposée au gradient.",
    "La p-valeur est la probabilité d'observer un résultat au moins aussi extrême sous l'hypothèse nulle.",
]


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    from app.db import get_conn, init_db
    from app.ingestion.pipeline import ingest_file

    path = tmp_path_factory.mktemp("eval") / "cours_eval.pdf"
    doc = pymupdf.open()
    for texte in PAGES:
        doc.new_page().insert_textbox(pymupdf.Rect(50, 50, 550, 800), texte, fontsize=11)
    doc.save(path)

    init_db()
    with get_conn() as conn:
        conn.execute("TRUNCATE documents, chunks RESTART IDENTITY")
    ingest_file(path, subject="ml")


def test_evaluation_complete(corpus, monkeypatch, tmp_path):
    from app.evaluation import runner
    from app.evaluation.dataset import EvalItem
    from app.evaluation.judge import Verdict
    from app.generation.prompts import NO_ANSWER

    def fake_answer(question, chunks):
        return NO_ANSWER if "football" in question else "Réponse appuyée sur le cours [1]."

    monkeypatch.setattr(runner, "answer", fake_answer)
    monkeypatch.setattr(runner.judge_module, "judge",
                        lambda q, expected, answer, chunks: Verdict(True, True, "ok"))

    items = [
        EvalItem(id="1", question="Comment la descente de gradient ajuste les poids ?",
                 expected_answer="Dans la direction opposée au gradient.",
                 expected_sources=[{"title": "cours_eval", "page": 2}]),
        EvalItem(id="2", question="Que mesure la p-valeur sous l'hypothèse nulle ?",
                 expected_answer="La probabilité d'un résultat au moins aussi extrême.",
                 expected_sources=[{"title": "cours_eval", "page": 3}]),
        EvalItem(id="3", question="Qui a gagné le football ?", in_corpus=False),
    ]
    results, summary = runner.run(items, k=2)

    assert summary["recall_at_2"] == 1.0
    assert summary["mrr"] == 1.0
    assert summary["faithfulness"] == 1.0
    assert summary["refusal_accuracy"] == 1.0
    assert summary["false_refusal_rate"] == 0.0

    json_path, md_path = runner.save_report("test", 2, True, True, results, summary, directory=tmp_path)
    assert json.loads(json_path.read_text(encoding="utf-8"))["summary"]["recall_at_2"] == 1.0
    assert "Recall@2 | 100.0%" in md_path.read_text(encoding="utf-8")

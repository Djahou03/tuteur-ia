import json

import pytest

from app.evaluation.dataset import ExpectedSource, load_dataset
from app.evaluation.judge import parse_json
from app.evaluation.metrics import ItemResult, first_hit_rank, has_citation, is_refusal, summarize
from app.generation.prompts import NO_ANSWER


def test_rang_de_la_premiere_bonne_source():
    retrieved = [("chap1", 2), ("Chap2", 5), ("chap2", 6)]
    assert first_hit_rank(retrieved, [ExpectedSource(title="chap2", page=5)]) == 2  # la casse du titre ne compte pas
    assert first_hit_rank(retrieved, [ExpectedSource(title="chap9", page=1)]) is None


def test_refus_et_citations():
    assert is_refusal(f"Désolé. {NO_ANSWER}")
    assert not is_refusal("La descente de gradient ajuste les poids [1].")
    assert has_citation("ajuste les poids [2].") and not has_citation("sans source")


def test_resume():
    results = [
        ItemResult("a", "q", True, [], hit_rank=1, answer="x [1]", refused=False, cited=True,
                   faithful=True, correct=True),
        ItemResult("b", "q", True, [], hit_rank=2, answer="y", refused=False, cited=False,
                   faithful=False, correct=True),
        ItemResult("c", "q", True, [], hit_rank=None, answer=NO_ANSWER, refused=True, cited=False),
        ItemResult("d", "q", False, [], answer=NO_ANSWER, refused=True),
    ]
    s = summarize(results, k=5)
    assert s["recall_at_5"] == 0.667
    assert s["mrr"] == 0.5  # (1 + 1/2 + 0) / 3
    assert s["faithfulness"] == 0.5
    assert s["citation_rate"] == 0.5  # le refus de « c » est exclu
    assert s["false_refusal_rate"] == 0.333
    assert s["refusal_accuracy"] == 1.0


def test_json_du_juge_entoure_de_texte():
    texte = 'Voici : ```json\n{"fidele": true, "correcte": false}\n```'
    assert parse_json(texte) == {"fidele": True, "correcte": False}


def test_chargement_du_jeu(tmp_path):
    path = tmp_path / "q.jsonl"
    lignes = [
        {"id": "1", "question": "q", "expected_answer": "r", "expected_sources": [{"title": "t", "page": 1}]},
        {"id": "2", "question": "hors cours", "in_corpus": False},
    ]
    path.write_text("\n".join(json.dumps(ligne) for ligne in lignes) + "\n\n", encoding="utf-8")
    assert [i.id for i in load_dataset(path)] == ["1", "2"]


def test_jeu_invalide(tmp_path):
    path = tmp_path / "q.jsonl"
    path.write_text('{"id": "1", "question": "sans source attendue"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="ligne 1"):
        load_dataset(path)


def test_exemple_fourni_valide():
    from pathlib import Path

    exemple = Path(__file__).parents[2] / "data" / "eval" / "questions.example.jsonl"
    assert len(load_dataset(exemple)) == 6

import pytest

from app.generation.quiz import Passage, validate

PASSAGE = Passage(1, "GL_3", 32, "The spiral model was proposed by Barry Boehm in 1986.")


def _sortie(**changes):
    data = {"question": "Qui a proposé le modèle en spirale ?",
            "options": ["Barry Boehm", "Winston Royce", "Fred Brooks", "Ada Lovelace"],
            "answer": 0, "explanation": "La slide attribue le modèle à Barry Boehm."}
    data.update(changes)
    return data


def test_bonne_reponse_suivie_apres_melange():
    for _ in range(20):
        q = validate(_sortie(), PASSAGE)
        assert q.options[q.answer] == "Barry Boehm"
        assert q.page == 32


def test_la_bonne_reponse_ne_reste_pas_toujours_en_tete():
    positions = {validate(_sortie(), PASSAGE).answer for _ in range(50)}
    assert len(positions) > 1


def test_indice_donne_en_texte_accepte():
    q = validate(_sortie(answer="2"), PASSAGE)
    assert q.options[q.answer] == "Fred Brooks"


@pytest.mark.parametrize("changes", [
    {"options": ["A", "B", "C"]},
    {"options": ["A", "a", "B", "C"]},
    {"answer": 4},
    {"answer": "première"},
    {"question": "  "},
])
def test_sortie_invalide_refusee(changes):
    with pytest.raises(ValueError):
        validate(_sortie(**changes), PASSAGE)

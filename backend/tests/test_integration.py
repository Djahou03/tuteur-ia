"""Parcours complet : PDF, base, recherche, API.

Ces tests tournent seulement si une base PostgreSQL + pgvector de test est fournie :
    TEST_DATABASE_URL=postgresql://tuteur:tuteur@localhost:5432/tuteur_test pytest
Aucun modèle n'est appelé : la réponse du LLM est simulée.
"""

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
def pdf_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("cours") / "cours_test.pdf"
    doc = pymupdf.open()
    for texte in PAGES:
        doc.new_page().insert_textbox(pymupdf.Rect(50, 50, 550, 800), texte, fontsize=11)
    doc.save(path)
    return path


@pytest.fixture(scope="module")
def document(pdf_path):
    from app.db import get_conn, init_db
    from app.ingestion.pipeline import ingest_file

    init_db()
    with get_conn() as conn:
        conn.execute("TRUNCATE documents, chunks RESTART IDENTITY")
    return ingest_file(pdf_path, subject="deep_learning")


def test_ingestion(document):
    document_id, n_chunks = document
    assert n_chunks == 3  # page courte, donc un seul passage par page


def test_recherche_trouve_la_bonne_page(document):
    from app.retrieval.vector import search

    resultats = search("Comment la descente de gradient ajuste les poids ?", k=3)
    assert resultats[0].page == 2
    assert resultats[0].subject == "deep_learning"


def test_api_chat(document, monkeypatch):
    from fastapi.testclient import TestClient

    from app.api import chat
    from app.main import app

    monkeypatch.setattr(chat, "answer", lambda question, chunks: "Réponse factice [1]")
    with TestClient(app) as client:
        reponse = client.post("/chat/sync", json={"question": "p-valeur hypothèse nulle"})
        assert reponse.status_code == 200
        corps = reponse.json()
        assert corps["answer"] == "Réponse factice [1]"
        assert corps["sources"][0]["page"] == 3

        documents = client.get("/documents").json()
        assert documents[0]["status"] == "ready"


def test_api_quiz(document, monkeypatch):
    from fastapi.testclient import TestClient

    from app.generation import quiz
    from app.main import app

    monkeypatch.setattr(quiz, "MIN_WORDS", 5)  # pages de test plus courtes qu'une vraie slide
    sortie = {"question": "Que fait la descente de gradient ?",
              "options": ["Elle ajuste les poids", "Elle trie les données", "Elle compresse", "Elle chiffre"],
              "answer": 0, "explanation": "Elle ajuste les poids pour diminuer la perte."}
    monkeypatch.setattr(quiz, "generate_question",
                        lambda passage, attempts=2: quiz.validate(dict(sortie), passage))

    document_id, _ = document
    with TestClient(app) as client:
        reponse = client.post("/quiz", json={"document_id": document_id, "n_questions": 2,
                                             "topic": "descente de gradient"})
        assert reponse.status_code == 200, reponse.text
        questions = reponse.json()["questions"]
        assert len(questions) == 2
        assert questions[0]["page"] == 2  # le passage le plus proche du thème
        assert questions[0]["options"][questions[0]["answer"]] == "Elle ajuste les poids"

        sans_theme = client.post("/quiz", json={"document_id": document_id, "n_questions": 3}).json()
        assert [q["page"] for q in sans_theme["questions"]] == [1, 2, 3]  # dans l'ordre du cours

        assert client.post("/quiz", json={"document_id": 999}).status_code == 404

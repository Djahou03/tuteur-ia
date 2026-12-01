from app.ingestion.chunker import chunk_document
from app.ingestion.parser import Page
from app.retrieval import vector
from app.retrieval.vector import RetrievedChunk


class MotsCommuns:
    """Reranker de test : score = nombre de mots partagés avec la question."""

    def scores(self, question, passages):
        mots = set(question.lower().split())
        return [len(mots & set(p.lower().split())) for p in passages]


def _chunk(i, contenu):
    return RetrievedChunk(i, 1, "cours", "matiere", i, contenu, score=1.0 - i / 10)


def test_reranker_reordonne_et_coupe(monkeypatch):
    monkeypatch.setattr(vector, "get_reranker", lambda: MotsCommuns())
    candidats = [_chunk(1, "titre du cours"), _chunk(2, "le modèle en spirale de Boehm"), _chunk(3, "autre")]
    resultat = vector.rerank("qui a proposé le modèle en spirale", candidats, k=2)
    assert [c.page for c in resultat] == [2, 1]


def test_sans_reranker_ordre_conserve():
    candidats = [_chunk(1, "a"), _chunk(2, "b"), _chunk(3, "c")]
    assert [c.page for c in vector.rerank("question", candidats, k=2)] == [1, 2]


def test_slides_identiques_indexees_une_fois():
    sommaire = "SWEBOK\n• Software requirements\n• Software design\n• Software testing"
    pages = [Page(1, sommaire), Page(2, "Software requirements in detail, with several kinds of needs"),
             Page(3, sommaire)]
    assert [c.page for c in chunk_document(pages, 500, 100, min_words=5)] == [1, 2]

from app.ingestion.chunker import chunk_document, chunk_text, split_paragraphs
from app.ingestion.parser import Page


def test_paragraphes_et_mots_coupes():
    texte = "La descente de gra-\ndient ajuste les poids.\n\nDeuxième   paragraphe."
    assert split_paragraphs(texte) == ["La descente de gradient ajuste les poids.", "Deuxième paragraphe."]


def test_aucun_passage_ne_depasse_la_taille_max():
    texte = " ".join(f"Phrase numéro {i} sur la rétropropagation." for i in range(200))
    chunks = chunk_text(texte, max_chars=300, overlap_chars=60)
    assert len(chunks) > 1
    assert all(len(c) <= 300 for c in chunks)


def test_chevauchement_entre_passages():
    texte = " ".join(f"Idée {i} du cours." for i in range(100))
    chunks = chunk_text(texte, max_chars=200, overlap_chars=50)
    # la dernière phrase du premier passage réapparaît dans le second
    assert chunks[0].split(". ")[-1].rstrip(".") in chunks[1]


def test_un_passage_reste_sur_sa_page():
    pages = [Page(1, "Texte de la page un. " * 30), Page(2, "Texte de la page deux.")]
    chunks = chunk_document(pages, max_chars=200, overlap_chars=40)
    assert {c.page for c in chunks} == {1, 2}
    assert all("deux" not in c.content for c in chunks if c.page == 1)
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_page_vide_ignoree():
    assert chunk_document([Page(1, "   \n ")], max_chars=200, overlap_chars=40) == []


def test_passage_trop_court_ecarte():
    pages = [Page(1, "Back to wooclap"), Page(2, "Software engineering management\n• Planning\n• Reviewing")]
    chunks = chunk_document(pages, max_chars=200, overlap_chars=40, min_words=5)
    assert [c.page for c in chunks] == [2]

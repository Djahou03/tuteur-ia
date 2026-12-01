from app.ingestion.chunker import split_paragraphs
from app.ingestion.cleaner import clean_pages, repeated_lines
from app.ingestion.parser import Page

ENTETE = "UNIVERSITÉ PARIS CITÉ"


def _slides():
    return [
        Page(1, f"1\n{ENTETE}\nA bit of history\n• Pascal builds the pascaline in 1642"),
        Page(2, f"2\n{ENTETE}\nA bit of history\nhttps://app.wooclap.com/L3GLS0\nBack to wooclap"),
        Page(3, f"3\n{ENTETE}\nA bit of history\n• 1948: first software on the Manchester Baby"),
        Page(4, f"4\n{ENTETE}\nWhat could go wrong?\n• Ariane 5 explodes in 1996"),
    ]


def test_entetes_repetes_detectes():
    assert repeated_lines(_slides()) == {ENTETE, "A bit of history"}


def test_lignes_parasites_retirees():
    pages = clean_pages(_slides())
    assert pages[1].text.strip() == ""
    assert pages[0].text.strip() == "• Pascal builds the pascaline in 1642"
    assert "What could go wrong?" in pages[3].text


def test_paragraphes_conserves():
    pages = [Page(i, f"{ENTETE}\nTitre {i}\n\nCorps du slide {i}") for i in range(1, 5)]
    assert split_paragraphs(clean_pages(pages)[0].text) == ["Titre 1", "Corps du slide 1"]


def test_court_document_intact():
    pages = [Page(1, f"{ENTETE}\nContenu"), Page(2, f"{ENTETE}\nAutre")]
    assert clean_pages(pages)[0].text == f"{ENTETE}\nContenu"

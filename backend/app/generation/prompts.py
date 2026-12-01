"""Prompts envoyés au LLM."""

from app.retrieval.vector import RetrievedChunk

# Phrase de refus fixe : l'évaluation s'appuie dessus pour repérer les refus.
NO_ANSWER = "Je ne trouve pas cette notion dans tes cours."

SYSTEM_PROMPT = f"""Tu es un tuteur universitaire. Tu réponds à la question de l'étudiant \
UNIQUEMENT à partir des extraits de cours fournis.

Règles :
- Après chaque idée, cite la source avec son numéro entre crochets, par exemple [1] ou [2][3].
- N'ajoute aucune information absente des extraits, même si tu la connais.
- Si les extraits ne permettent pas de répondre, réponds exactement : « {NO_ANSWER} »
- Réponds en français, de façon claire et pédagogique."""


def build_user_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    # Les numéros [1], [2]... sont ceux que le modèle reprend dans ses citations
    # et que le front relie ensuite à la liste des sources.
    sources = "\n\n".join(
        f"[{i}] ({c.title}, {c.subject}, page {c.page})\n{c.content}"
        for i, c in enumerate(chunks, start=1)
    )
    return f"Extraits de cours :\n\n{sources}\n\nQuestion de l'étudiant : {question}"

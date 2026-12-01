"""Génération de QCM à partir des passages d'un cours.

Chaque question est tirée d'un seul passage : la page de ce passage sert de
source à la correction, et le modèle n'a sous les yeux que ce qu'il doit
interroger, ce qui limite les questions inventées.
"""

import logging
import random
from dataclasses import dataclass

import numpy as np

from app.config import settings
from app.db import get_conn
from app.embeddings import get_embedder
from app.evaluation.judge import parse_json
from app.generation.llm import get_client

log = logging.getLogger(__name__)

N_OPTIONS = 4
# En dessous, un passage n'a pas assez de matière pour une question à quatre choix
MIN_WORDS = 25

QUIZ_SYSTEM = """Tu es un enseignant qui prépare un QCM de révision.
On te donne un extrait de cours. Écris UNE question à choix multiples qui vérifie la compréhension
d'une notion importante de l'extrait.

Règles :
- La question et les réponses sont en français, même si l'extrait est en anglais.
- 4 propositions, une seule correcte. Les 3 autres sont plausibles mais clairement fausses d'après l'extrait.
- La bonne réponse doit se trouver dans l'extrait. N'utilise aucune connaissance extérieure.
- Pas de proposition du type « toutes les réponses » ou « aucune réponse ».
- L'explication dit en une ou deux phrases pourquoi la bonne réponse est correcte, d'après l'extrait.

Réponds UNIQUEMENT avec un objet JSON :
{"question": "...", "options": ["...", "...", "...", "..."], "answer": index de la bonne réponse (0 à 3),
 "explanation": "..."}"""


@dataclass
class Passage:
    document_id: int
    title: str
    page: int
    content: str


@dataclass
class QuizQuestion:
    question: str
    options: list[str]
    answer: int
    explanation: str
    title: str
    page: int


def pick_passages(document_id: int, n: int, topic: str | None = None) -> list[Passage]:
    """Passages assez riches du document : les plus proches du thème s'il y en a un, sinon au hasard.

    Sans thème, les passages tirés sont remis dans l'ordre des pages, pour que le
    quiz suive le déroulé du cours tout en couvrant plusieurs parties.
    """
    sql = ("SELECT d.id, d.title, c.page, c.content FROM chunks c "
           "JOIN documents d ON d.id = c.document_id "
           "WHERE d.id = %s AND d.status = 'ready' ")
    params: list = [document_id]
    if topic:
        sql += "ORDER BY c.embedding <=> %s"
        params.append(np.array(get_embedder().embed_query(topic), dtype=np.float32))
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    candidates = [r for r in rows if len(r[3].split()) >= MIN_WORDS]
    if topic:
        chosen = candidates[:n]
    else:
        chosen = sorted(random.sample(candidates, min(n, len(candidates))), key=lambda r: r[2])
    return [Passage(*r) for r in chosen]


def validate(data: dict, passage: Passage) -> QuizQuestion:
    """Contrôle la sortie du modèle et mélange les propositions.

    Le mélange se fait ici et pas dans le prompt : les petits modèles placent
    très souvent la bonne réponse en premier.
    """
    question = str(data.get("question", "")).strip()
    options = [str(o).strip() for o in data.get("options", [])]
    explanation = str(data.get("explanation", "")).strip()
    try:
        answer = int(data.get("answer"))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"indice de réponse invalide : {data.get('answer')!r}") from exc

    if not question:
        raise ValueError("question vide")
    if len(options) != N_OPTIONS or not all(options):
        raise ValueError(f"{N_OPTIONS} propositions attendues, {len(options)} reçues")
    if len({o.lower() for o in options}) != N_OPTIONS:
        raise ValueError("propositions en double")
    if not 0 <= answer < N_OPTIONS:
        raise ValueError(f"indice de réponse hors limites : {answer}")

    correct = options[answer]
    random.shuffle(options)
    return QuizQuestion(question, options, options.index(correct), explanation,
                        passage.title, passage.page)


def generate_question(passage: Passage, attempts: int = 2) -> QuizQuestion:
    """Une question pour un passage ; une sortie mal formée a droit à un second essai."""
    last_error: Exception | None = None
    for _ in range(attempts):
        completion = get_client().chat.completions.create(
            model=settings.llm_model,
            temperature=0.4,  # un peu de variété d'un quiz à l'autre sur le même passage
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": QUIZ_SYSTEM},
                {"role": "user", "content": f"Extrait ({passage.title}, page {passage.page}) :\n\n{passage.content}"},
            ],
        )
        try:
            return validate(parse_json(completion.choices[0].message.content or ""), passage)
        except ValueError as exc:
            last_error = exc
    raise ValueError(f"page {passage.page} : {last_error}")


def generate_quiz(document_id: int, n_questions: int, topic: str | None = None) -> list[QuizQuestion]:
    # Quelques passages de réserve, pour remplacer ceux dont la question échoue
    passages = pick_passages(document_id, n_questions + 3, topic)
    questions: list[QuizQuestion] = []
    for passage in passages:
        if len(questions) == n_questions:
            break
        try:
            questions.append(generate_question(passage))
        except ValueError as exc:
            log.warning("Question écartée : %s", exc)
    return questions

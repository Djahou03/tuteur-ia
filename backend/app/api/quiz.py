"""Route du quiz : QCM générés à partir d'un cours."""

from dataclasses import asdict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.generation import quiz

router = APIRouter(tags=["quiz"])


class QuizRequest(BaseModel):
    document_id: int
    n_questions: int = Field(5, ge=1, le=10)
    # Thème facultatif (« chemin critique », « modèle en V »...) : le quiz se concentre dessus
    topic: str | None = Field(None, max_length=200)


@router.post("/quiz")
def create_quiz(request: QuizRequest):
    """Génère un QCM, bonnes réponses et explications comprises.

    Les réponses partent avec les questions : la correction se fait dans le
    navigateur, ce qui suffit pour un outil de révision personnel.
    """
    topic = (request.topic or "").strip() or None
    if not quiz.pick_passages(request.document_id, 1):
        raise HTTPException(404, "Cours introuvable, pas encore indexé, ou trop court pour un quiz.")
    try:
        questions = quiz.generate_quiz(request.document_id, request.n_questions, topic)
    except Exception as exc:
        raise HTTPException(502, f"Le modèle de langage n'a pas pu générer le quiz : {exc}") from exc
    if not questions:
        raise HTTPException(502, "Aucune question exploitable n'a été produite par le modèle.")
    return {"questions": [asdict(q) for q in questions]}

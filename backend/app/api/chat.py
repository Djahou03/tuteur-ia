"""Routes de questions-réponses."""

import json
from collections.abc import Iterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.generation.llm import answer, stream_answer
from app.retrieval.vector import RetrievedChunk, search

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    subject: str | None = None


class Source(BaseModel):
    n: int  # le numéro cité dans la réponse : [1], [2]...
    document_id: int
    title: str
    subject: str
    page: int
    score: float
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]


def _sources(chunks: list[RetrievedChunk]) -> list[Source]:
    return [
        Source(n=i, document_id=c.document_id, title=c.title, subject=c.subject, page=c.page,
               score=round(c.score, 4), excerpt=c.content[:300])
        for i, c in enumerate(chunks, start=1)
    ]


def _sse(event: str, data: dict) -> str:
    # Format Server-Sent Events : un bloc "event/data" terminé par une ligne vide
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    """Réponse en streaming (SSE) : des événements `token`, puis `sources`, puis `done`."""
    chunks = search(request.question, request.subject)

    def events() -> Iterator[str]:
        # Une fois le flux ouvert, le code HTTP est déjà parti en 200 :
        # une erreur ne peut plus être signalée que par un événement dédié.
        try:
            for text in stream_answer(request.question, chunks):
                yield _sse("token", {"text": text})
            yield _sse("sources", {"sources": [s.model_dump() for s in _sources(chunks)]})
            yield _sse("done", {})
        except Exception as exc:
            yield _sse("error", {"message": str(exc)})

    return StreamingResponse(events(), media_type="text/event-stream")


@router.post("/chat/sync", response_model=ChatResponse)
def chat_sync(request: ChatRequest) -> ChatResponse:
    """Même réponse en un seul bloc JSON, plus simple à exploiter dans les tests et l'évaluation."""
    chunks = search(request.question, request.subject)
    return ChatResponse(answer=answer(request.question, chunks), sources=_sources(chunks))

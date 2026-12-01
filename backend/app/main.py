"""Application FastAPI. Lancement en développement : uvicorn app.main:app --reload"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import chat, documents, quiz
from app.config import settings
from app.db import init_db

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Tuteur IA", version="0.1.0", lifespan=lifespan)

# CORS grand ouvert : pratique tant que le front peut tourner sur un autre port.
# À restreindre avant toute mise en ligne.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(quiz.router)


@app.get("/health")
def health():
    return {"status": "ok"}


# Le front est servi à la racine. Le montage vient en dernier,
# sinon il intercepterait les routes de l'API déclarées au-dessus.
if settings.frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")

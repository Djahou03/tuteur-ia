"""Accès à PostgreSQL (avec l'extension pgvector)."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from app.config import settings

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def init_db() -> None:
    """Crée l'extension, les tables et les index manquants (sans effet s'ils existent)."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8").replace("{dim}", str(settings.embedding_dim))
    with psycopg.connect(settings.database_url, autocommit=True) as conn:
        conn.execute(sql)


@contextmanager
def get_conn() -> Iterator[psycopg.Connection]:
    """Connexion qui sait lire et écrire le type `vector`.

    La transaction est validée à la sortie du bloc, annulée en cas d'exception.
    """
    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        yield conn

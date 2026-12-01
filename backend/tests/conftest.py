"""Réglages communs aux tests : embeddings factices, pas de reranker, et base de test si elle est fournie."""

import os

# Posé avant tout import de app : les réglages sont lus au premier import
os.environ["EMBEDDING_PROVIDER"] = "fake"
os.environ["RERANKER_PROVIDER"] = "none"
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

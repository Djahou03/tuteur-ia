-- {dim} est remplacé au démarrage par EMBEDDING_DIM (voir db.init_db).
-- Changer de modèle d'embeddings implique donc de recréer la table chunks.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id          SERIAL PRIMARY KEY,
    subject     TEXT NOT NULL,                     -- matière (nom du dossier dans data/raw)
    title       TEXT NOT NULL,
    filename    TEXT NOT NULL,
    n_pages     INT,
    status      TEXT NOT NULL DEFAULT 'pending',   -- pending | ready | error
    error       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks (
    id           SERIAL PRIMARY KEY,
    document_id  INT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page         INT NOT NULL,                     -- page d'origine, utilisée pour les citations
    chunk_index  INT NOT NULL,                     -- ordre du passage dans le document
    content      TEXT NOT NULL,
    embedding    vector({dim}) NOT NULL,
    -- Version "mots-clés" du passage, calculée par PostgreSQL.
    -- Pas encore interrogée : elle servira à la recherche hybride.
    tsv          tsvector GENERATED ALWAYS AS (to_tsvector('french', content)) STORED
);

-- HNSW : recherche approchée des plus proches voisins, rapide même sur beaucoup de passages
CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks (document_id);

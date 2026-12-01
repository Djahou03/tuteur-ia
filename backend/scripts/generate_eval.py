"""Génère des questions candidates à partir de passages tirés au hasard dans les cours.

    python -m scripts.generate_eval --n 40

Ces questions sont des brouillons. Certaines sont fausses ou maladroites, et beaucoup
reprennent le vocabulaire exact du passage, ce qui rend la recherche artificiellement
facile. Elles partent donc dans un fichier à part, data/eval/candidates.jsonl, marquées
"a_verifier", et ne rejoignent questions.jsonl qu'une fois relues et reformulées.
Les questions hors cours ne sont pas générées ici.
"""

import argparse
import json

from app.config import settings
from app.db import get_conn
from app.evaluation.judge import parse_json
from app.generation.llm import get_client

PROMPT = """Voici un extrait d'un cours universitaire :

\"\"\"{content}\"\"\"

Écris UNE question d'étudiant à laquelle cet extrait répond, et la réponse attendue en une ou deux phrases,
uniquement à partir de l'extrait. Formule la question avec tes propres mots, sans recopier l'extrait.
Réponds UNIQUEMENT avec un objet JSON : {{"question": "...", "reponse": "..."}}"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Génère des questions candidates.")
    parser.add_argument("--n", type=int, default=30, help="nombre de questions à proposer")
    parser.add_argument("--min-chars", type=int, default=200,
                        help="longueur minimale d'un passage (les slides de titre n'apportent rien)")
    args = parser.parse_args()

    with get_conn() as conn:
        chunks = conn.execute(
            "SELECT d.title, d.subject, c.page, c.content FROM chunks c "
            "JOIN documents d ON d.id = c.document_id "
            "WHERE d.status = 'ready' AND length(c.content) >= %s ORDER BY random() LIMIT %s",
            (args.min_chars, args.n),
        ).fetchall()
    if not chunks:
        raise SystemExit("Aucun passage indexé pour l'instant (scripts.ingest n'a pas encore tourné ?)")

    out = settings.eval_dir / "candidates.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with out.open("w", encoding="utf-8") as f:
        for i, (title, subject, page, content) in enumerate(chunks, start=1):
            # Un passage qui fait échouer le modèle est sauté, le reste continue
            try:
                completion = get_client().chat.completions.create(
                    model=settings.llm_model, temperature=0.3,
                    messages=[{"role": "user", "content": PROMPT.format(content=content)}],
                )
                data = parse_json(completion.choices[0].message.content or "")
                item = {
                    "id": f"gen-{i:03d}", "question": data["question"], "subject": subject,
                    "expected_answer": data["reponse"],
                    "expected_sources": [{"title": title, "page": page}],
                    "a_verifier": True,
                }
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
                written += 1
                print(f"{i}/{len(chunks)}  {data['question']}")
            except Exception as exc:
                print(f"{i}/{len(chunks)}  ignoré ({exc})")

    print(f"\n{written} questions écrites dans {out} (brouillons, à relire avant usage).")


if __name__ == "__main__":
    main()

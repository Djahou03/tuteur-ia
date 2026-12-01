"""Interroge le tuteur depuis le terminal.

    python -m scripts.ask "Comment fonctionne la descente de gradient ?"
    python -m scripts.ask "..." --subject deep_learning
    python -m scripts.ask "..." --no-llm      # passages trouvés uniquement, sans génération
"""

import argparse

from app.generation.llm import stream_answer
from app.retrieval.vector import search


def main() -> None:
    parser = argparse.ArgumentParser(description="Interroge le tuteur.")
    parser.add_argument("question")
    parser.add_argument("--subject", help="limite la recherche à une matière")
    parser.add_argument("--no-llm", action="store_true", help="n'appelle pas le LLM")
    args = parser.parse_args()

    chunks = search(args.question, args.subject)
    print("Passages trouvés :\n")
    for i, c in enumerate(chunks, start=1):
        print(f"[{i}] {c.title} ({c.subject}), page {c.page}  score={c.score:.3f}")
        print(f"    {c.content[:200]}{'…' if len(c.content) > 200 else ''}\n")

    if not args.no_llm:
        print("Réponse :\n")
        for text in stream_answer(args.question, chunks):
            print(text, end="", flush=True)
        print()


if __name__ == "__main__":
    main()

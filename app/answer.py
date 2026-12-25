from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

from app.embed import get_client
from app.search import hybrid_search

load_dotenv()
ANSWER_MODEL = os.getenv("GEMINI_ANSWER_MODEL", "gemini-3.8-flash")


def answer_question(repo_name: str, question: str, k: int = 5) -> dict:
    """Search a repository and answer from the matching code chunks."""
    if not question.strip():
        raise ValueError("Question cannot be empty.")

    hits = hybrid_search(repo_name, question, k=k)
    sources = [
        {
            "id": f"S{i}",
            "file": hit["file"],
            "start_line": hit["start_line"],
            "end_line": hit["end_line"],
            "kind": hit["kind"],
            "name": hit["name"],
        }
        for i, hit in enumerate(hits, start=1)
    ]

    if not hits:
        return {
            "answer": "I could not find relevant code in this repository to answer that question.",
            "sources": [],
        }

    context = "\n\n".join(
        f"[S{i}] {hit['file']}:{hit['start_line']}-{hit['end_line']} "
        f"({hit['kind']} {hit['name']})\n{hit['code']}"
        for i, hit in enumerate(hits, start=1)
    )
    prompt = f"""You answer questions about source code.
Use only the supplied code snippets as evidence. If they do not contain enough information, say so clearly.
Keep the answer direct. Cite supporting snippets inline with labels such as [S1] or [S2]. Do not make up file names or line numbers.

Question:
{question}

Retrieved code:
{context}
"""

    response = get_client().models.generate_content(
        model=ANSWER_MODEL,
        contents=prompt,
    )
    answer = (response.text or "").strip()
    if not answer:
        answer = "The model returned an empty answer. Please try the question again."

    return {"answer": answer, "sources": sources}


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit('Usage: python -m app.answer <repo-name> "<question>"')

    result = answer_question(sys.argv[1], " ".join(sys.argv[2:]))
    print(result["answer"])
    if result["sources"]:
        print("\nSources:")
        for source in result["sources"]:
            print(
                f"  [{source['id']}] {source['file']}:{source['start_line']}-{source['end_line']}"
            )


if __name__ == "__main__":
    main()

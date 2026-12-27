import contextlib
import io
import json
import sys

from app.embed import embed_texts
from app.search import MODES

K = 5


def first_rank(hits, expected):
    for rank, h in enumerate(hits, 1):
        if h["file"] in expected:
            return rank
    return None


def main(repo_name, path="eval/questions.json"):
    with open(path, encoding="utf-8") as f:
        items = json.load(f)
    questions = [it["question"] for it in items]
    print(f"{len(items)} questions loaded. Embedding questions (one-time) ...")
    embed_texts(questions, "RETRIEVAL_QUERY")

    results = {}
    for mode, fn in MODES.items():
        ranks = []
        for it in items:
            with contextlib.redirect_stdout(io.StringIO()):
                hits = fn(repo_name, it["question"], k=K)
            expected = set(it.get("expected_files") or [it["expected_file"]])
            ranks.append(first_rank(hits, expected))
        results[mode] = ranks

    n = len(items)
    print(f"\n{'Mode':<8} {'Hit@1':>7} {'Hit@5':>7} {'MRR':>7}")
    for mode, ranks in results.items():
        hit1 = sum(1 for r in ranks if r == 1)
        hit5 = sum(1 for r in ranks if r is not None)
        mrr = sum(1 / r for r in ranks if r) / n
        print(f"{mode:<8} {hit1:>3}/{n:<3} {hit5:>3}/{n:<3} {mrr:>7.2f}")

    print("\nPer question (rank of the first correct file, '-' = not in top 5):")
    for i, it in enumerate(items):
        row = "  ".join(f"{m}:{results[m][i] or '-'}" for m in results)
        print(f"  {row}   {it['question'][:60]}")


if __name__ == "__main__":
    main(sys.argv[1], *sys.argv[2:3])

import random
import sys

from app.chunker import chunk_repo
from app.ingest import clone_repo, list_code_files


def main(source, n=20, seed=11):
    repo = clone_repo(source)
    chunks = chunk_repo(repo, list_code_files(repo))
    funcs = [
        c for c in chunks
        if c["kind"] == "function" and "(part" not in c["name"]
        and "/tests/" not in c["file"]
        and not c["name"].split(".")[-1].startswith("_")
    ]
    random.seed(seed)
    for c in random.sample(funcs, min(n, len(funcs))):
        first = [line.strip() for line in c["code"].splitlines() if line.strip()][:3]
        print(f"\n{c['file']}  ::  {c['name']}")
        for line in first:
            print("     ", line[:100])


if __name__ == "__main__":
    main(sys.argv[1])

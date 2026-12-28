import sys
from collections import Counter

from app.chunker import chunk_repo
from app.embed import get_collection, indexable_chunks
from app.ingest import clone_repo, list_code_files, repo_name_from_url


def summarize(title, counter):
    print(f"\n{title}: {sum(counter.values())}")
    by_file = Counter()
    for (file, _, _, _), n in counter.items():
        by_file[file] += n
    for file, n in by_file.most_common(8):
        print(f"  {n:3d}  {file}")
    for (file, start, end, name), _ in list(counter.items())[:5]:
        print(f"      e.g. {file}:{start}-{end}  {name}")


def main(source):
    repo = clone_repo(source)
    name = repo_name_from_url(source)
    current = indexable_chunks(chunk_repo(repo, list_code_files(repo)))
    now = Counter((c["file"], c["start_line"], c["end_line"], c["name"]) for c in current)

    data = get_collection(name).get(include=["metadatas"])
    stored = Counter((m["file"], m["start_line"], m["end_line"], m["name"]) for m in data["metadatas"])

    print(f"Chunker now: {len(current)} | Chroma: {len(data['ids'])}")
    summarize("In Chroma but not produced by the chunker now", stored - now)
    summarize("Produced by the chunker now but not in Chroma", now - stored)


if __name__ == "__main__":
    main(sys.argv[1])

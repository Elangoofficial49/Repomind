import sys

from app.chunker import chunk_file
from app.ingest import clone_repo, read_file


def ranges(nums):
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append((start, prev))
            start = prev = n
    if start is not None:
        out.append((start, prev))
    return out


def main(source, rel_path):
    repo = clone_repo(source)
    text = read_file(repo, rel_path)
    lines = text.splitlines()
    covered = set()
    for c in chunk_file(rel_path, "python", text):
        covered.update(range(c["start_line"], c["end_line"] + 1))
    missing = [i for i, line in enumerate(lines, 1) if line.strip() and i not in covered]
    for a, b in ranges(missing):
        print(f"lines {a}-{b}: {lines[a - 1].strip()[:80]}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

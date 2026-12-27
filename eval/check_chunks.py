import random
import sys

from app.chunker import MAX_CHARS, chunk_repo
from app.ingest import clone_repo, list_code_files, read_file


def verdict(ok):
    return "PASS" if ok else "FAIL"


def main(source):
    repo = clone_repo(source)
    files = list_code_files(repo)
    chunks = chunk_repo(repo, files)

    by_file = {}
    for c in chunks:
        by_file.setdefault(c["file"], []).append(c)

    mismatches, no_chunks = [], []
    empty = too_big = 0
    nonblank_total = uncovered_total = 0
    worst = []

    for f in files:
        lines = read_file(repo, f["path"]).splitlines()
        file_chunks = by_file.get(f["path"], [])
        if not file_chunks:
            no_chunks.append(f["path"])

        covered = set()
        for c in file_chunks:
            s, e = c["start_line"], c["end_line"]
            covered.update(range(s, e + 1))
            joined = "\n".join(lines[s - 1:e])
            if c["code"] != joined and c["code"] not in joined:
                mismatches.append((f["path"], s, e, c["name"]))
            if not c["code"].strip():
                empty += 1
            if len(c["code"]) > MAX_CHARS:
                too_big += 1

        nonblank = sum(1 for line in lines if line.strip())
        missing = [i for i, line in enumerate(lines, 1) if line.strip() and i not in covered]
        nonblank_total += nonblank
        uncovered_total += len(missing)
        if missing:
            worst.append((len(missing), f["path"]))

    coverage = 100 * (1 - uncovered_total / nonblank_total) if nonblank_total else 100

    print(f"\nFiles: {len(files)} | Chunks: {len(chunks)}")
    print(f"[{verdict(not mismatches)}] Line numbers match the real file (mismatches: {len(mismatches)})")
    for m in mismatches[:5]:
        print("     ", m)
    print(f"[{verdict(empty == 0)}] Empty chunks: {empty}")
    print(f"[{verdict(too_big == 0)}] Chunks bigger than {MAX_CHARS} chars: {too_big}")
    print(f"[{verdict(not no_chunks)}] Files with zero chunks: {len(no_chunks)}")
    for p in no_chunks[:5]:
        print("     ", p)
    print(f"[INFO] Lines covered by chunks: {coverage:.1f}% ({uncovered_total} non-blank lines not in any chunk)")
    for count, path in sorted(worst, reverse=True)[:5]:
        print(f"      {count} uncovered lines in {path}")

    print("\nManual spot check (use Ctrl+G in VS Code to verify the line numbers):")
    random.seed(7)
    for c in random.sample(chunks, min(3, len(chunks))):
        first = c["code"].splitlines()[0] if c["code"].strip() else ""
        print(f"  {c['file']}:{c['start_line']}-{c['end_line']}  [{c['kind']}] {c['name']}")
        print(f"      first line: {first[:80]}")


if __name__ == "__main__":
    main(sys.argv[1])
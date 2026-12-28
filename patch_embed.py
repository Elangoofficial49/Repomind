import sys

INDEXABLE_CODE = '''SKIP_LANGUAGES = {"json"}   # data files (translations, lock files) are noise for code questions
MIN_LOOSE_CHARS = 80        # tiny module/line chunks carry almost no meaning


def indexable_chunks(chunks):
    """Decide which chunks go into the index. Used by indexing and by the check scripts."""
    kept = []
    for c in chunks:
        if c["language"] in SKIP_LANGUAGES:
            continue
        if c["kind"] in ("module", "lines") and len(c["code"].strip()) < MIN_LOOSE_CHARS:
            continue
        kept.append(c)
    return kept


'''


def patch(path, edits):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        text = fh.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    for old, new in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if text.count(o) != 1:
            sys.exit(f"Patch failed in {path}: this text was not found exactly once:\n{old}")
        text = text.replace(o, n)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    print("Patched", path)


patch("app/embed.py", [
    ("def index_chunks(", INDEXABLE_CODE + "def index_chunks("),
    (
        '    chunks = chunk_repo(repo_path, list_code_files(repo_path))\n'
        '    SKIP_LANGS = {"markdown", "json", "yaml"}\n'
        '    chunks = [c for c in chunks if c["language"] not in SKIP_LANGS and len(c["code"].strip()) >= 80]\n',
        '    chunks = indexable_chunks(chunk_repo(repo_path, list_code_files(repo_path)))\n',
    ),
])

patch("eval/check_embeddings.py", [
    ("from app.embed import embed_texts, get_collection\n",
     "from app.embed import embed_texts, get_collection, indexable_chunks\n"),
    ("    chunks = chunk_repo(repo, list_code_files(repo))\n",
     "    chunks = indexable_chunks(chunk_repo(repo, list_code_files(repo)))\n"),
])

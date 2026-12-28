import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from google import genai
from google.genai import types

from app.ingest import clone_repo, list_code_files, repo_name_from_url
from app.chunker import chunk_repo

load_dotenv()

EMBED_MODEL = "gemini-embedding-001"
DB_DIR = "chroma_db"
CACHE_DB = "embed_cache.db"
EMBED_BATCH = 10      # chunks per API call
PAUSE_SECONDS = 6   # pause after each call
ADD_BATCH = 500       # chunks per Chroma add

_client = None


def get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def _cache_con():
    con = sqlite3.connect(CACHE_DB)
    con.execute("CREATE TABLE IF NOT EXISTS emb (key TEXT PRIMARY KEY, vec TEXT)")
    return con


def _key(text, task_type):
    raw = f"{EMBED_MODEL}|{task_type}|{text}".encode("utf8")
    return hashlib.sha256(raw).hexdigest()


def embed_texts(texts, task_type):
    """Turn texts into vectors. Embeddings are cached on disk and failures are retried."""
    client = get_client()
    con = _cache_con()
    keys = [_key(t, task_type) for t in texts]

    found = {}
    for k in set(keys):
        row = con.execute("SELECT vec FROM emb WHERE key=?", (k,)).fetchone()
        if row:
            found[k] = json.loads(row[0])

    todo = [i for i, k in enumerate(keys) if k not in found]
    print(f"  Cached: {len(texts) - len(todo)} | To embed: {len(todo)}")

    for start in range(0, len(todo), EMBED_BATCH):
        idxs = todo[start:start + EMBED_BATCH]
        batch = [texts[i] for i in idxs]
        for attempt in range(8):
            try:
                result = client.models.embed_content(
                    model=EMBED_MODEL,
                    contents=batch,
                    config=types.EmbedContentConfig(task_type=task_type),
                )
                break
            except Exception as e:
                wait = min(10 * (2 ** attempt), 120)
                print(f"  Embedding error ({str(e)[:80]}). Retry in {wait}s ...")
                time.sleep(wait)
        else:
            con.close()
            raise RuntimeError("Embedding failed after retries. Run again later; progress is saved.")

        for i, emb in zip(idxs, result.embeddings):
            vec = list(emb.values)
            found[keys[i]] = vec
            con.execute("INSERT OR REPLACE INTO emb VALUES (?, ?)", (keys[i], json.dumps(vec)))
        con.commit()
        print(f"  Embedded {len(texts) - len(todo) + start + len(idxs)}/{len(texts)}")
        time.sleep(PAUSE_SECONDS)

    con.close()
    return [found[k] for k in keys]


def collection_name(repo_name):
    safe = re.sub(r"[^a-zA-Z0-9._-]", "-", repo_name).strip("-._")
    return f"repo-{safe}"[:60].rstrip("-._")


def get_collection(repo_name, reset=False):
    chroma = chromadb.PersistentClient(path=DB_DIR)
    name = collection_name(repo_name)
    if reset:
        try:
            chroma.delete_collection(name)
        except Exception:
            pass
    return chroma.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})


def chunk_to_text(c):
    """Text that is embedded: file + name + code (improves retrieval)."""
    return f"File: {c['file']}\n{c['kind']}: {c['name']}\n\n{c['code']}"


SKIP_LANGUAGES = {"json"}   # data files (translations, lock files) are noise for code questions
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


def index_chunks(repo_name, chunks):
    col = get_collection(repo_name, reset=True)
    texts = [chunk_to_text(c) for c in chunks]
    print(f"Embedding {len(texts)} chunks ...")
    vectors = embed_texts(texts, "RETRIEVAL_DOCUMENT")

    ids = [f"{i}:{c['file']}:{c['start_line']}-{c['end_line']}" for i, c in enumerate(chunks)]
    docs = [c["code"] for c in chunks]
    metas = [
        {
            "file": c["file"], "name": c["name"], "kind": c["kind"],
            "language": c["language"],
            "start_line": c["start_line"], "end_line": c["end_line"],
        }
        for c in chunks
    ]
    for i in range(0, len(ids), ADD_BATCH):
        col.add(
            ids=ids[i:i + ADD_BATCH],
            embeddings=vectors[i:i + ADD_BATCH],
            documents=docs[i:i + ADD_BATCH],
            metadatas=metas[i:i + ADD_BATCH],
        )
    print(f"Stored {col.count()} chunks in Chroma collection '{col.name}'")
    return col


if __name__ == "__main__":
    import sys

    source = sys.argv[1]
    repo_path = clone_repo(source)
    name = Path(source).resolve().name if Path(source).is_dir() else repo_name_from_url(source)
    chunks = indexable_chunks(chunk_repo(repo_path, list_code_files(repo_path)))
    print(f"Repo name: {name} | Chunks: {len(chunks)}")
    index_chunks(name, chunks)
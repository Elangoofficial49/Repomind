import contextlib
import io
import random
import re
import sys

import numpy as np

from app.chunker import chunk_repo
from app.embed import embed_texts, get_collection, indexable_chunks
from app.ingest import clone_repo, list_code_files, repo_name_from_url
from app.search import vector_search


def verdict(ok):
    return "PASS" if ok else "FAIL"


def words(name):
    """detect_prompt_injection -> 'detect prompt injection'"""
    base = name.split(".")[-1]
    base = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", base)
    return base.replace("_", " ").strip()


def main(source):
    repo = clone_repo(source)
    name = repo_name_from_url(source)
    # Match app.embed: only these chunks are sent to Chroma.
    chunks = indexable_chunks(chunk_repo(repo, list_code_files(repo)))
    skip_languages = {"markdown", "json", "yaml"}
    chunks = [c for c in chunks if c["language"] not in skip_languages and len(c["code"].strip()) >= 80]
    col = get_collection(name)
    data = col.get(include=["embeddings", "documents", "metadatas"])
    ids, docs, metas = data["ids"], data["documents"], data["metadatas"]

    print(f"\nChunks now: {len(chunks)} | Stored in Chroma: {len(ids)}")
    print(f"[{verdict(len(chunks) == len(ids))}] Chunk count matches the index")
    if len(chunks) != len(ids):
        print("      The index may be stale. Rebuild it with: python -m app.embed", source)

    try:
        vecs = np.asarray(data["embeddings"], dtype=float)
        same_size = vecs.ndim == 2
    except ValueError:
        vecs, same_size = None, False
    print(f"[{verdict(same_size)}] All vectors have the same size" + (f" ({vecs.shape[1]} numbers)" if same_size else ""))
    if not same_size:
        return

    bad = int((~np.isfinite(vecs).all(axis=1)).sum())
    zero = int((np.linalg.norm(vecs, axis=1) < 1e-6).sum())
    print(f"[{verdict(bad == 0 and zero == 0)}] Broken or all-zero vectors: {bad + zero}")

    # Test 1: querying with a chunk's own vector should return that chunk
    random.seed(3)
    sample = random.sample(range(len(ids)), min(30, len(ids)))
    ok = 0
    for i in sample:
        res = col.query(query_embeddings=[vecs[i].tolist()], n_results=1)
        if res["ids"][0][0] == ids[i] or res["documents"][0][0] == docs[i]:
            ok += 1
    print(f"[{verdict(ok == len(sample))}] Self-retrieval: {ok}/{len(sample)} chunks found themselves")

    # Test 2: turn function names into questions and check that vector search finds them
    cands = [m for m in metas
             if m["kind"] == "function" and "(part" not in m["name"]
             and not m["name"].split(".")[-1].startswith("_")]
    random.seed(5)
    picked = random.sample(cands, min(20, len(cands)))
    questions = [words(m["name"]) for m in picked]
    print("\nEmbedding the questions (this can take a while) ...")
    embed_texts(questions, "RETRIEVAL_QUERY")

    hits = 0
    print("\nName-based search test:")
    for m, q in zip(picked, questions):
        with contextlib.redirect_stdout(io.StringIO()):
            top = vector_search(name, q, k=5)
        found = any(h["file"] == m["file"] and h["name"] == m["name"] for h in top)
        hits += found
        print(f"  {'OK  ' if found else 'MISS'} '{q}' -> {m['file']} :: {m['name']}")
    rate = 100 * hits / len(picked) if picked else 0
    print(f"\n[{verdict(rate >= 80)}] Top-5 hit rate: {hits}/{len(picked)} ({rate:.0f}%)")
    print("(This is an easy test: the function name is part of the embedded text. Below 80% means a problem with the embeddings.)")


if __name__ == "__main__":
    main(sys.argv[1])
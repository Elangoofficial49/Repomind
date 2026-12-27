import re
import sys

from rank_bm25 import BM25Okapi

from app.embed import embed_texts, get_collection
from app.rerank import rerank



STOPWORDS = {
    "where", "is", "the", "a", "an", "of", "in", "how", "what", "does", "do",
    "to", "are", "for", "and", "or", "which", "this", "that", "it", "i", "me",
}

_bm25_cache = {}


def tokenize(text):
    """camelCase and snake_case-a words-a udaikkum: detectPromptInjection -> detect prompt injection."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def vector_search(repo_name, question, k=5):
    col = get_collection(repo_name)
    query_vec = embed_texts([question], "RETRIEVAL_QUERY")[0]
    res = col.query(query_embeddings=[query_vec], n_results=k)

    hits = []
    for id_, doc, meta, dist in zip(
        res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        hits.append({"id": id_, **meta, "code": doc, "distance": dist})
    return hits


def _build_bm25(repo_name):
    if repo_name in _bm25_cache:
        return _bm25_cache[repo_name]
    col = get_collection(repo_name)
    data = col.get(include=["documents", "metadatas"])
    ids, docs, metas = data["ids"], data["documents"], data["metadatas"]
    tokens = [tokenize(f"{m['file']} {m['name']} {d}") for d, m in zip(docs, metas)]
    bm25 = BM25Okapi(tokens)
    _bm25_cache[repo_name] = (bm25, ids, docs, metas)
    return _bm25_cache[repo_name]


def bm25_search(repo_name, question, k=5):
    bm25, ids, docs, metas = _build_bm25(repo_name)
    scores = bm25.get_scores(tokenize(question))
    order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
    return [
        {"id": ids[i], **metas[i], "code": docs[i], "bm25": float(scores[i])}
        for i in order if scores[i] > 0
    ]


def is_noise(hit):
    """Import-only chunk maadhiri chinna module chunks-a skip pannum."""
    return hit["kind"] == "module" and len(hit["code"].strip()) < 200


def hybrid_search(repo_name, question, k=5, pool=20, rrf_k=60):
    vec = vector_search(repo_name, question, k=pool)
    kw = bm25_search(repo_name, question, k=pool)

    scores, by_id = {}, {}
    for ranked in (vec, kw):
        rank = 0
        for h in ranked:
            if is_noise(h):
                continue
            rank += 1
            scores[h["id"]] = scores.get(h["id"], 0) + 1 / (rrf_k + rank)
            by_id.setdefault(h["id"], h)

    top = sorted(scores, key=scores.get, reverse=True)[:k]
    return [{**by_id[i], "rrf": scores[i]} for i in top]


def vector_rerank_search(repo_name, question, k=5, pool=10):
    """Imports-only chunks-a neekki, top pool candidates-a reranker-ku anuppum."""
    cands = [h for h in vector_search(repo_name, question, k=pool + 10) if not is_noise(h)][:pool]
    return rerank(question, cands, top_n=k)

MODES = {
    "vector_rerank": vector_rerank_search,
    "bm25": bm25_search,
    "hybrid": hybrid_search,
    "vector_rerank": vector_rerank_search,
}

def show(h):
    score = ", ".join(f"{key} {h[key]:.3f}" for key in ("distance", "bm25", "rrf") if key in h)
    print(f"\n{h['file']}:{h['start_line']}-{h['end_line']}  [{h['kind']}] {h['name']}  ({score})")
    print("\n".join(h["code"].splitlines()[:3]))


if __name__ == "__main__":
    repo_name = sys.argv[1]
    if sys.argv[2] in MODES:
        mode, question = sys.argv[2], " ".join(sys.argv[3:])
    else:
        mode, question = "hybrid", " ".join(sys.argv[2:])

    print(f"Mode: {mode}")
    for hit in MODES[mode](repo_name, question):
        show(hit)

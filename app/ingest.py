"""Offline ingestion: corpus -> sections -> 480/50 token chunks -> embeddings
-> vector store. Re-runnable (same ids upsert). Bumps the cache version so
stale answers die after a re-index."""
import json, os
from .chunking import chunk_document
from .embeddings import get_embedder
from .vectorstores import get_store

def ingest(corpus_dir=None, store=None, cache=None, verbose=True):
    corpus_dir = corpus_dir or os.path.join(os.path.dirname(__file__), "..", "data", "corpus")
    manifest = json.load(open(os.path.join(corpus_dir, "manifest.json")))
    store = store or get_store()
    embedder = get_embedder()
    total = 0
    for m in manifest:
        md = open(os.path.join(corpus_dir, m["doc_id"] + ".md")).read()
        chunks = chunk_document(m["doc_id"], md,
                                {"allowed_roles": m["allowed_roles"], "owner_team": m["owner_team"],
                                 "region": m["region"], "topic": m["topic"]})
        vecs = embedder.embed([c.text for c in chunks])
        store.upsert(chunks, vecs)
        total += len(chunks)
        if verbose:
            print(f"{m['doc_id']}: {len(chunks)} chunks")
    if cache:
        cache.invalidate_all()
    if verbose:
        print(f"total chunks: {total}")
    return store

if __name__ == "__main__":
    ingest()

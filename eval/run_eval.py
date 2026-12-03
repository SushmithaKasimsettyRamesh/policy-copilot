"""Retrieval evaluation against the golden dataset.
Metrics: hit@k (recall@k with one relevant doc), precision@k on the DOC level,
section hit@k, and MRR. Run with different env settings to compare configs:
  CHUNK_TOKENS=480 CHUNK_OVERLAP=50 python -m eval.run_eval
  CHUNK_TOKENS=200 CHUNK_OVERLAP=0  python -m eval.run_eval
Interview point: a change to chunking/embeddings/reranking is only accepted
if these numbers improve on the golden set, same as a model change."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.ingest import ingest
from app.embeddings import get_embedder
from app.rerank import get_reranker

def load_golden():
    path = os.path.join(os.path.dirname(__file__), "..", "data", "golden", "golden.jsonl")
    return [json.loads(l) for l in open(path)]

def evaluate(k=5, wide_k=20, use_reranker=True, groups=("risk", "legal", "security"), verbose=True):
    store = ingest(verbose=False)
    embedder = get_embedder()
    reranker = get_reranker() if use_reranker else None
    golden = load_golden()
    hits = sec_hits = 0
    rr_total = 0.0
    prec_total = 0.0
    misses = []
    for g in golden:
        qvec = embedder.embed([g["question"]])[0]
        res = store.search(g["question"], qvec, list(groups), k=wide_k)
        if reranker:
            res = reranker.rerank(g["question"], res, k=k)
        else:
            res = res[:k]
        docs = [c.source for c in res]
        ok = g["expected_doc"] in docs
        hits += ok
        if not ok:
            misses.append((g["qid"], g["question"], g["expected_doc"], docs[:3]))
        if ok:
            rank = docs.index(g["expected_doc"]) + 1
            rr_total += 1.0 / rank
        prec_total += docs.count(g["expected_doc"]) / len(docs) if docs else 0
        sec_hits += any(c.source == g["expected_doc"] and g["expected_section"] in c.section for c in res)
    n = len(golden)
    out = {"n": n, "k": k, "hit@k (recall)": round(hits / n, 3),
           "section_hit@k": round(sec_hits / n, 3),
           "MRR": round(rr_total / n, 3), "precision@k": round(prec_total / n, 3),
           "reranker": bool(reranker)}
    if verbose:
        print(json.dumps(out, indent=1))
        for m in misses[:5]:
            print("MISS", m)
    return out

if __name__ == "__main__":
    evaluate()

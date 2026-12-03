"""Three stores, one interface: upsert(chunks, vectors) and
search(query, qvec, groups, k) -> hybrid results.
- memory: BM25 + cosine, merged with RRF (mirrors what managed services do)
- qdrant: local experiments (docker or :memory:); client-side RRF with BM25
- azure_search: production; native hybrid (BM25 + vector) in one query
Interview point: hybrid = keyword list + vector list merged by Reciprocal
Rank Fusion; access control = filter applied in the QUERY, before the LLM."""
import math
from rank_bm25 import BM25Okapi
from .config import VECTOR_BACKEND, EMBED_DIM

def rrf(rank_lists, k=60):
    scores = {}
    for ranks in rank_lists:
        for pos, cid in enumerate(ranks):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + pos + 1)
    return sorted(scores, key=scores.get, reverse=True)

def _tok(t): return t.lower().split()

class MemoryStore:
    def __init__(self):
        self.chunks, self.vecs, self.bm25 = [], [], None
    def upsert(self, chunks, vectors):
        self.chunks += chunks; self.vecs += vectors
        self.bm25 = BM25Okapi([_tok(c.text) for c in self.chunks])
    def _allowed(self, c, groups):
        acl = c.meta.get("allowed_roles", ["all"])
        return "all" in acl or any(g in acl for g in groups)
    def search(self, query, qvec, groups, k=5, kw_k=20, vec_k=20):
        idx = [i for i, c in enumerate(self.chunks) if self._allowed(c, groups)]
        # keyword side
        bs = self.bm25.get_scores(_tok(query))
        kw = sorted(idx, key=lambda i: bs[i], reverse=True)[:kw_k]
        # vector side
        def cos(a, b): return sum(x*y for x, y in zip(a, b))
        vs = sorted(idx, key=lambda i: cos(self.vecs[i], qvec), reverse=True)[:vec_k]
        order = rrf([[self.chunks[i].id for i in kw], [self.chunks[i].id for i in vs]])
        by_id = {c.id: c for c in self.chunks}
        return [by_id[cid] for cid in order[:k]]

class QdrantStore:
    """Qdrant for local experimentation. url=':memory:' runs fully in-process."""
    def __init__(self, url=None, collection="policies"):
        import os
        from qdrant_client import QdrantClient, models
        self.models = models
        url = url or os.getenv("QDRANT_URL", ":memory:")
        self.client = QdrantClient(location=":memory:") if url == ":memory:" else QdrantClient(url=url)
        self.collection = collection
        if not self.client.collection_exists(collection):
            self.client.create_collection(
                collection,
                vectors_config=models.VectorParams(size=EMBED_DIM, distance=models.Distance.COSINE))
            # wrong EMBED_DIM here = the classic dimension-mismatch upsert error
        self._texts = {}   # id -> text for BM25 side of client-side hybrid
        self._bm25 = None
    def upsert(self, chunks, vectors):
        pts = [self.models.PointStruct(
                   id=i, vector=v,
                   payload={"cid": c.id, "text": c.text, "source": c.source,
                            "section": c.section, **c.meta})
               for i, (c, v) in enumerate(zip(chunks, vectors), start=len(self._texts))]
        self.client.upsert(self.collection, pts)
        for c in chunks: self._texts[c.id] = c
        self._bm25 = BM25Okapi([_tok(c.text) for c in self._texts.values()])
    def search(self, query, qvec, groups, k=5):
        flt = self.models.Filter(should=[
            self.models.FieldCondition(key="allowed_roles", match=self.models.MatchAny(any=["all"] + list(groups)))])
        hits = self.client.query_points(self.collection, query=qvec, limit=20,
                                        query_filter=flt, with_payload=True).points
        vec_ranked = [h.payload["cid"] for h in hits]
        ids = list(self._texts)
        bs = self._bm25.get_scores(_tok(query))
        pos = {cid: i for i, cid in enumerate(ids)}
        def ok(cid):
            acl = self._texts[cid].meta.get("allowed_roles", ["all"])
            return "all" in acl or any(g in acl for g in groups)
        kw_ranked = [cid for cid in sorted(ids, key=lambda cid: bs[pos[cid]], reverse=True) if ok(cid)][:20]
        order = rrf([kw_ranked, vec_ranked])
        return [self._texts[cid] for cid in order[:k] if cid in self._texts]

class AzureSearchStore:
    """Production store. Native hybrid: search_text (BM25) + vector query,
    merged with RRF by the service; optional semantic ranker on top."""
    def __init__(self):
        from .config import env
        from azure.core.credentials import AzureKeyCredential
        from azure.search.documents import SearchClient
        self.client = SearchClient(env("SEARCH_ENDPOINT"), env("SEARCH_INDEX", "policies"),
                                   AzureKeyCredential(env("SEARCH_API_KEY")))
    def upsert(self, chunks, vectors):
        import hashlib
        docs = [{"id": hashlib.md5(c.id.encode()).hexdigest(), "cid": c.id, "content": c.text,
                 "source": c.source, "section": c.section,
                 "allowed_roles": c.meta.get("allowed_roles", ["all"]),
                 "owner_team": c.meta.get("owner_team", ""),
                 "content_vector": v} for c, v in zip(chunks, vectors)]
        self.client.merge_or_upload_documents(docs)
    def search(self, query, qvec, groups, k=5):
        from azure.search.documents.models import VectorizedQuery
        from .chunking import Chunk
        allowed = ",".join(["all"] + list(groups))
        res = self.client.search(
            search_text=query,
            vector_queries=[VectorizedQuery(vector=qvec, k_nearest_neighbors=50, fields="content_vector")],
            filter=f"allowed_roles/any(r: search.in(r, '{allowed}', ','))",
            top=k)
        return [Chunk(id=r["cid"], text=r["content"], source=r["source"],
                      section=r["section"], meta={"allowed_roles": r["allowed_roles"]}) for r in res]

def get_store():
    if VECTOR_BACKEND == "qdrant": return QdrantStore()
    if VECTOR_BACKEND == "azure_search": return AzureSearchStore()
    return MemoryStore()

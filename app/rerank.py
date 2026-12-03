"""Reranking: retrieve wide (top 20), rerank, keep top 3-5.
- cross_encoder: ms-marco MiniLM cross-encoder scores (query, chunk) PAIRS
  together — more accurate than comparing two separate embeddings, but slower,
  so it only runs on the shortlist.
- lexical: offline stand-in (token overlap) so the pipeline shape is identical
  in tests."""
from .config import RERANKER

class LexicalReranker:
    def rerank(self, query, chunks, k=5):
        q = set(query.lower().split())
        scored = sorted(chunks, key=lambda c: -len(q & set(c.text.lower().split())))
        return scored[:k]

class CrossEncoderReranker:
    def __init__(self, model="cross-encoder/ms-marco-MiniLM-L-6-v2"):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(model)
    def rerank(self, query, chunks, k=5):
        scores = self.model.predict([(query, c.text) for c in chunks])
        order = sorted(range(len(chunks)), key=lambda i: -scores[i])
        return [chunks[i] for i in order[:k]]

def get_reranker():
    if RERANKER == "cross_encoder": return CrossEncoderReranker()
    if RERANKER == "none": return None
    return LexicalReranker()

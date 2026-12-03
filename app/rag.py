"""Online query path: guardrails -> cache -> embed -> hybrid search (ACL
filter inside the query) -> rerank -> prompt -> LLM -> output guardrails.
Per-stage timings are logged (observability: think in traces)."""
import time
from .embeddings import get_embedder
from .rerank import get_reranker
from . import guardrails
from .llm_gateway import gateway

SYSTEM = (
    "You answer questions for operations and support staff using ONLY the numbered context. "
    "Cite like [1] after each claim. If the context does not answer the question, say you "
    "could not find it in the policy documents. Refuse questions on this blocked list "
    "instead of answering them: {blocked}. Be brief and clear."
)

class RagPipeline:
    def __init__(self, store, cache=None, wide_k=20, final_k=5):
        self.store = store
        self.cache = cache
        self.embedder = get_embedder()
        self.reranker = get_reranker()
        self.wide_k, self.final_k = wide_k, final_k

    def answer(self, question: str, groups):
        trace = {}
        t0 = time.time()
        question, issues, pii = guardrails.check_input(question)
        if "blocked_topic" in issues:
            return {"answer": "I can't help with that question.", "sources": [],
                    "trace": {"blocked": True}, "cached": False}
        if self.cache:
            hit = self.cache.get(question, groups)
            if hit:
                return {**hit, "cached": True}
        t = time.time(); qvec = self.embedder.embed([question])[0]; trace["embed_ms"] = int((time.time()-t)*1000)
        t = time.time(); hits = self.store.search(question, qvec, groups, k=self.wide_k); trace["search_ms"] = int((time.time()-t)*1000)
        if self.reranker:
            t = time.time(); hits = self.reranker.rerank(question, hits, k=self.final_k); trace["rerank_ms"] = int((time.time()-t)*1000)
        else:
            hits = hits[: self.final_k]
        if not hits:
            return {"answer": "I could not find this in the policy documents.", "sources": [], "trace": trace, "cached": False}
        ctx = "\n".join(f"[{i+1}] ({h.source} / {h.section})\n{h.text}" for i, h in enumerate(hits))
        user = f"Context:\n{ctx}\n\nQuestion: {question}"
        t = time.time()
        out = gateway().complete(SYSTEM.format(blocked="; ".join(guardrails.BLOCKED_TOPICS)), user)
        trace["llm_ms"] = int((time.time()-t)*1000)
        trace["total_ms"] = int((time.time()-t0)*1000)
        result = {"answer": out,
                  "sources": [{"n": i+1, "source": h.source, "section": h.section} for i, h in enumerate(hits)],
                  "trace": trace, "cached": False,
                  "guardrail_issues": issues + guardrails.check_output(out, hits)}
        if self.cache:
            self.cache.set(question, groups, result)
        return result

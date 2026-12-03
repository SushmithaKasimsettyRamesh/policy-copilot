"""The service: FastAPI app wiring every layer together.
Order per request: auth -> rate limit -> guardrails -> cache -> RAG -> output
guardrails. /metrics shows the gateway log. In production the user identity
comes from the API gateway's token, never from a client header."""
import os
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from .ingest import ingest
from .rag import RagPipeline
from .cache import AnswerCache
from .ratelimit import RateLimiter
from .memory import ConversationStore
from . import access

app = FastAPI(title="Policy Copilot")
state = {}

@app.on_event("startup")
def startup():
    cache = AnswerCache()
    store = ingest(verbose=False, cache=cache)
    state["rag"] = RagPipeline(store, cache=cache)
    state["limiter"] = RateLimiter()
    state["conv"] = ConversationStore()

class Ask(BaseModel):
    question: str
    thread_id: str = "default"

@app.get("/health")
def health(): return {"ok": True}

@app.post("/ask")
def ask(body: Ask, x_user: str = Header(default="tom")):
    if not state["limiter"].allow(x_user):
        raise HTTPException(429, "rate limit exceeded")
    groups = access.groups_for(x_user)
    if not groups:
        raise HTTPException(403, "unknown user")
    conv = state["conv"]
    conv.append(f"{x_user}:{body.thread_id}", "user", body.question)
    res = state["rag"].answer(body.question, groups)
    conv.append(f"{x_user}:{body.thread_id}", "assistant", res["answer"])
    return res

@app.get("/can-edit/{doc_id}")
def can_edit(doc_id: str, x_user: str = Header(default="tom")):
    import json
    manifest = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "corpus", "manifest.json")))
    doc = next((m for m in manifest if m["doc_id"] == doc_id), None)
    if not doc: raise HTTPException(404, "no such policy")
    return {"user": x_user, "doc": doc_id,
            "can_read": access.can_read(x_user, doc),
            "can_edit": access.can_edit_policy(x_user, doc)}

@app.get("/metrics")
def metrics():
    from .llm_gateway import gateway
    return {"llm_calls": gateway().log[-50:]}

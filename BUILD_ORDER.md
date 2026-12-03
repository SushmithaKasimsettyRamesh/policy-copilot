# Build it yourself, in company order

Each phase ends with something running. Don't start the next phase before the
"prove it" step passes. This is the order a real team ships in.

## Phase 1 — Data and golden set (day 1)
Build data_gen/make_corpus.py and make_golden.py.
Real-company step: the ops team writes the questions, a manager approves them
(the `approved_by` field). The golden set is the contract for every later change.
Prove it: 150 questions, each pointing at a real doc + section.
Lesson you'll hit: questions whose answer text appears identically in many docs
are INVALID golden items — no retriever can pick one winner. Remove or merge them.

## Phase 2 — Chunking (day 1-2)
app/tokens.py + app/chunking.py: split by headings, then 480-token windows
with 50 overlap. Prove it: pytest test_chunk_sizes, test_sections_kept.

## Phase 3 — Embeddings + store (day 2-3)
app/embeddings.py (start with the fake hashing embedder), app/vectorstores.py
MemoryStore with BM25 + cosine + RRF. Prove it: a golden question retrieves its doc.

## Phase 4 — Evaluation harness (day 3)  <- BEFORE tuning anything
eval/run_eval.py: hit@k, section hit, MRR. Baseline number written down.
Now you can answer "how do you compare chunking strategies": change one env var,
rerun, compare. CHUNK_TOKENS=200 vs 480 is one command each.

## Phase 5 — Generation with citations (day 4)
app/llm_gateway.py (fake extractive first), app/rag.py prompt with numbered
context. Prove it: eval/generation_eval.py citation_ok_rate = 1.0.

## Phase 6 — Access control (day 5)
app/access.py + data/users.yaml. RBAC filter inside the search query; ReBAC
can_edit_policy (owner team's policy_editor, or that team's manager).
Prove it: test_acl_blocks_restricted_docs, test_rebac_edit_rights.

## Phase 7 — Guardrails, cache, rate limit (day 6)
guardrails.py (PII, blocked topics, injection), cache.py (key includes groups,
version salt for invalidation), ratelimit.py (token bucket).
Prove it: the three matching tests.

## Phase 8 — Agent + tools + MCP (week 2)
agent/tools.py with TEAM CHECKS IN CODE, agent/graph.py routing, Postgres
checkpointer per thread_id, mcp_server/server.py exposing the same tools.
Prove it: test_agent_routes_and_team_checks.

## Phase 9 — API + UI (week 2)
app/api.py (auth -> rate limit -> cache -> rag), ui/streamlit_app.py.
Prove it: run both, switch users, watch ACL change the answers.

## Phase 10 — Qdrant, Docker, Azure (week 3)
VECTOR_BACKEND=qdrant + docker compose up; then deploy/azure_deploy.sh:
Blob -> AI Search (1536-dim HNSW index) -> Container Apps + Redis + Postgres,
API Management in front. Rerun the SAME eval against the real stack.

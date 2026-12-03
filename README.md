# Policy Copilot — an internal RAG + agent assistant, end to end

A working copy of the kind of system you built at work: an internal assistant that
answers payment / refund / risk policy questions with citations, looks up transactions,
scores risk with an XGBoost service, and respects who is allowed to see and change what.

Everything runs OFFLINE first (fake embedder + extractive fake LLM + in-memory store),
so you can learn each part with zero keys. Then you flip env vars to run the SAME code
on Qdrant (local experiments) and Azure (production).

## The two pipelines (say it this way in interviews)

OFFLINE / INGESTION
  Blob Storage -> load -> clean -> section split (Markdown headings)
  -> 480-token chunks, 50 overlap -> text-embedding-3-small (1536 dims)
  -> vector store (chunk text + vector + metadata: source, section, allowed_roles, owner_team)

ONLINE / QUERY
  question -> input guardrails (PII mask, blocked topics, injection check)
  -> cache check (key = question + user groups)
  -> embed question -> hybrid search (BM25 + vector, RRF merge) with ACL filter IN the query
  -> rerank top 20 -> top 5 -> prompt with numbered context -> LLM -> citations
  -> output guardrails -> log a trace (per-stage latency)

Wrapped by: evaluation (golden set), observability, rate limits, LLM gateway.

## The bug this project is really about

I added an answer cache to cut cost and latency, keyed on the question. Retrieval
filtered documents by access group correctly, and every test passed. But the cache
sits *in front of* retrieval — so on a cache hit, retrieval never runs, and the access
filter lives inside retrieval. A second user in a different access group was served
the first user's documents.

The fix is the key: question + sorted access groups + a version salt that `ingest`
bumps whenever documents change.

Reproduce it yourself — same question, two users, one allowed to read vendor
contracts and one not:

    python scripts/leak_demo.py                     # fixed    -> no leak
    UNSAFE_CACHE_KEY=1 python scripts/leak_demo.py  # the bug  -> leak

The guard against regression is `test_cache_is_group_scoped` in `tests/test_offline.py`:
same question, two group sets, assert the second is not a cache hit. That test was
written *after* the cache. It should have come first.

**The general rule:** a cache in front of an authorization boundary has to carry
identity in its key, or it is a way around that boundary. The same applies to
embedding caches, reranker caches, semantic caches and memoised query results.
Correctness tests do not catch this, because nothing is incorrect — it is correct
for the wrong person.

## Quick start (no keys needed)

    pip install -r requirements.txt
    python data_gen/make_corpus.py      # ~50 policy docs, ~600 pages
    python data_gen/make_golden.py      # 150 golden questions (manager-approved workflow)
    python data_gen/make_10k.py         # + a 10-K style filing with 12 more golden questions
    python -m pytest tests/ -q          # 11 tests: chunking, ACL, ReBAC, cache, agent...
    python -m eval.run_eval             # retrieval metrics on the golden set
    python -m eval.generation_eval      # groundedness / relevance / citations
    python -m eval.topk_sweep           # recall@k vs precision@k: pick k with data
    uvicorn app.api:app --reload        # the API
    streamlit run ui/streamlit_app.py   # the front end (pip install streamlit)

Try in the UI: switch user between tom / rita and ask
"What risk score sends a transaction in US to manual review?" — tom gets nothing
(ACL filter), rita gets the answer. Ask "risk score of TXN1004" as tom -> tool denied.

## Switching backends (the whole point of the design)

| env var | offline | local experiments | production |
|---|---|---|---|
| EMBED_BACKEND | fake | fake or openai | azure (text-embedding-3-small) |
| VECTOR_BACKEND | memory | qdrant | azure_search |
| LLM_BACKEND | fake | fake or openai | azure |
| RERANKER | lexical | cross_encoder | cross_encoder / semantic ranker |

Local stack: `docker compose up` (qdrant + redis + postgres + api + ui).
Production: `deploy/azure_deploy.sh` step by step, then Azure API Management in front
for rate limiting and auth.

## Where each interview topic lives

| Topic | File |
|---|---|
| Token-based chunking 480/50, section-aware | app/chunking.py, app/tokens.py |
| Embeddings, dimension mismatch ("bracket") | app/embeddings.py |
| Qdrant vs Azure AI Search, hybrid + RRF | app/vectorstores.py |
| Cross-encoder reranking | app/rerank.py |
| RBAC / ACL / ReBAC (who can EDIT policies) | app/access.py, data/users.yaml |
| Guardrails in/out, blocked-topic list in prompt | app/guardrails.py, app/rag.py |
| LLM gateway: retries, fallback, cost log | app/llm_gateway.py |
| Cache keyed by question+groups, invalidation | app/cache.py |
| Rate limit (token bucket) | app/ratelimit.py |
| Memory vs cache, thread_id, Postgres checkpointer | app/memory.py |
| Agent routing + team-checked tools + XGBoost tool | agent/graph.py, agent/tools.py |
| MCP server over the same tools | mcp_server/server.py |
| Golden set + precision@k / recall@k / MRR | data_gen/make_golden.py, eval/run_eval.py |
| Top-k precision/recall tradeoff | eval/topk_sweep.py |
| 10-K filing practice doc + questions | data_gen/make_10k.py |
| SharePoint sync (Graph API, permissions -> ACL) | deploy/sharepoint_sync.py |
| Groundedness / LLM-as-judge | eval/generation_eval.py |
| Streamlit front end | ui/streamlit_app.py |
| Docker, compose, Azure deploy | Dockerfile, docker-compose.yml, deploy/ |

Read BUILD_ORDER.md to rebuild it yourself in the same order a company team would.
Read INTERVIEW_NOTES.md for the one-paragraph answer each component gives you.
Read AZURE.md for the exact local -> Azure service mapping.

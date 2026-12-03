# Local -> Azure mapping (same code, different env)

| Piece | Local / experiment | Production (Azure) |
|---|---|---|
| Document storage | data/corpus folder | Blob Storage container |
| Vector store | Qdrant (docker / :memory:) | Azure AI Search (HNSW, 1536 dims) |
| Hybrid search | BM25 + vector, client-side RRF | native hybrid in one query (+ semantic ranker option) |
| ACL filter | payload filter (MatchAny) | `allowed_roles/any(r: search.in(...))` OData filter |
| Embeddings | fake hashing (offline) | text-embedding-3-small deployment, 1536 dims |
| LLM | fake extractive | gpt-4o-mini / gpt-4o deployment via Azure OpenAI |
| Cache | in-memory dict | Azure Cache for Redis |
| Identity | data/users.yaml | Entra ID groups in the JWT, resolved at the gateway |
| Checkpointer / history | in-memory | Azure Database for PostgreSQL (langgraph PostgresSaver, one thread_id per conversation) |
| Rate limit | token bucket in app | Azure API Management policy |
| Serving | uvicorn | Container Apps (ACR image, 1-3 replicas) |
| Secrets | .env | Container Apps secrets / Key Vault + managed identity |
| Tracing | trace dict in response | Application Insights |

Gotchas that make good interview stories:
- Dimension mismatch: index created 1536, you switch embedder -> upserts rejected
  (Qdrant) or garbage similarity (if sizes happen to match). Re-embed everything
  after any model change.
- Qdrant is great locally but one more service to run in prod; AI Search was
  already paid for, already inside the compliance boundary, and gives hybrid +
  security trimming natively. That's the real reason companies pick it.
- Keys here are for simplicity; production uses managed identity + Key Vault.

import os

def env(name: str, default=None):
    v = os.getenv(name, default)
    if v is None:
        raise RuntimeError(f"Missing env var: {name}")
    return v

CHUNK_TOKENS = int(os.getenv("CHUNK_TOKENS", "480"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
EMBED_BACKEND = os.getenv("EMBED_BACKEND", "fake")
VECTOR_BACKEND = os.getenv("VECTOR_BACKEND", "memory")
LLM_BACKEND = os.getenv("LLM_BACKEND", "fake")
RERANKER = os.getenv("RERANKER", "lexical")
# text-embedding-3-small -> 1536. The fake embedder uses 256 so local mode stays light.
EMBED_DIM = {"fake": 256, "openai": 1536, "azure": 1536}[EMBED_BACKEND]

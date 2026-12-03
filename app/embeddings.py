"""Embedding backends behind one interface.
- fake: feature-hashing bag-of-words (offline; cosine similarity still means
  word overlap, so local experiments behave sensibly)
- openai/azure: text-embedding-3-small (1536 dims)
Interview point: question and documents MUST use the same model; changing the
model means re-embedding everything, and the index dimension must match
(the "dimension bracket" error in Qdrant: collection created with one size,
vectors arriving with another -> rejected upsert)."""
import hashlib, math, re
from .config import EMBED_BACKEND, EMBED_DIM

_WORD = re.compile(r"[a-z0-9]+")

class FakeEmbedder:
    dim = 256
    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in _WORD.findall(t.lower()):
                h = int(hashlib.md5(w.encode()).hexdigest(), 16)
                v[h % self.dim] += 1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out

class OpenAIEmbedder:
    dim = 1536
    def __init__(self, azure=False):
        from .config import env
        if azure:
            from openai import AzureOpenAI
            self.client = AzureOpenAI(azure_endpoint=env("AZURE_OPENAI_ENDPOINT"),
                                      api_key=env("AZURE_OPENAI_API_KEY"),
                                      api_version=env("AZURE_OPENAI_API_VERSION", "2024-10-21"))
            self.model = env("EMBED_DEPLOYMENT", "text-embedding-3-small")
        else:
            from openai import OpenAI
            self.client = OpenAI()
            self.model = "text-embedding-3-small"
    def embed(self, texts):
        out = []
        for i in range(0, len(texts), 64):   # batch for rate limits
            r = self.client.embeddings.create(model=self.model, input=texts[i:i+64])
            out += [d.embedding for d in r.data]
        return out

def get_embedder():
    if EMBED_BACKEND == "fake":
        return FakeEmbedder()
    return OpenAIEmbedder(azure=(EMBED_BACKEND == "azure"))

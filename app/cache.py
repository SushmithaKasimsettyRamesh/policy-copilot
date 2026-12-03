"""Answer cache for frequent questions.
Key = normalized question + sorted user groups  ->  a cached answer can never
leak across access levels. TTL for freshness; ingest bumps a VERSION salt so
every old entry dies the moment documents change (invalidation strategy)."""
import hashlib, json, os, time

class MemoryCache:
    def __init__(self): self.d = {}
    def get(self, k):
        v = self.d.get(k)
        if not v: return None
        exp, data = v
        if time.time() > exp: self.d.pop(k, None); return None
        return data
    def set(self, k, data, ttl): self.d[k] = (time.time() + ttl, data)

class RedisCache:
    def __init__(self, url):
        import redis; self.r = redis.from_url(url)
    def get(self, k):
        v = self.r.get(k); return json.loads(v) if v else None
    def set(self, k, data, ttl): self.r.setex(k, ttl, json.dumps(data))

class AnswerCache:
    def __init__(self):
        url = os.getenv("REDIS_URL")
        self.backend = RedisCache(url) if url else MemoryCache()
        self.ttl = int(os.getenv("CACHE_TTL_SECONDS", "86400"))
        self.version = "v1"
    def _key(self, question, groups):
        norm = " ".join(question.lower().split())
        if os.getenv("UNSAFE_CACHE_KEY") == "1":
            # DEMO ONLY - this is the original bug, kept so it can be reproduced.
            # Keying on the question alone means a cache hit skips retrieval, and
            # the access filter lives inside retrieval, so it never runs. A second
            # user in a different access group is served the first user's documents.
            raw = f"{self.version}|{norm}"
        else:
            raw = f"{self.version}|{norm}|{','.join(sorted(groups))}"
        return "ans:" + hashlib.sha256(raw.encode()).hexdigest()
    def get(self, question, groups):
        v = self.backend.get(self._key(question, groups))
        return json.loads(json.dumps(v)) if v else None   # copy: callers can't mutate the stored entry
    def set(self, question, groups, answer):
        self.backend.set(self._key(question, groups), json.loads(json.dumps(answer)), self.ttl)
    def invalidate_all(self):
        self.version = f"v{time.time_ns()}"   # new salt -> all old keys unreachable

"""Token-bucket rate limit per user (in prod this sits at the API gateway,
e.g. Azure API Management; the logic is the same)."""
import os, time

class RateLimiter:
    def __init__(self, per_min=None):
        self.capacity = per_min or int(os.getenv("RATE_LIMIT_PER_MIN", "20"))
        self.state = {}   # user -> (tokens, last_ts)
    def allow(self, user: str) -> bool:
        tokens, last = self.state.get(user, (self.capacity, time.time()))
        now = time.time()
        tokens = min(self.capacity, tokens + (now - last) * self.capacity / 60.0)
        if tokens < 1:
            self.state[user] = (tokens, now); return False
        self.state[user] = (tokens - 1, now); return True

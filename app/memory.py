"""Conversation memory (NOT the cache: memory = what this user said earlier,
cache = saved computation). One thread_id per conversation; in production the
LangGraph PostgresSaver checkpointer persists graph state per thread_id, so a
conversation survives restarts and supports human-in-the-loop pauses."""
import time

class ConversationStore:
    def __init__(self):
        self.threads = {}   # thread_id -> list of turns
    def append(self, thread_id, role, content):
        self.threads.setdefault(thread_id, []).append(
            {"role": role, "content": content, "ts": time.time()})
    def history(self, thread_id, last_n=6):
        return self.threads.get(thread_id, [])[-last_n:]
    def summary(self, thread_id):
        turns = self.threads.get(thread_id, [])
        return " | ".join(t["content"][:60] for t in turns if t["role"] == "user")[-500:]

def get_checkpointer():
    """LangGraph checkpointer: Postgres in prod, memory otherwise."""
    import os
    url = os.getenv("POSTGRES_URL")
    if url:
        from langgraph.checkpoint.postgres import PostgresSaver
        return PostgresSaver.from_conn_string(url)
    try:
        from langgraph.checkpoint.memory import InMemorySaver
        return InMemorySaver()
    except Exception:
        return None

"""Token counting. Tries tiktoken (what OpenAI models use); falls back to a
word-based approximation so everything still runs offline.
Interview point: chunk sizes are set in TOKENS (480 with 50 overlap), because
model context and cost are measured in tokens, not characters."""
try:
    import tiktoken
    _enc = tiktoken.get_encoding("cl100k_base")
    def encode(text: str): return _enc.encode(text)
    def decode(toks): return _enc.decode(toks)
    APPROX = False
except Exception:
    def encode(text: str): return text.split()
    def decode(toks): return " ".join(toks)
    APPROX = True

def count(text: str) -> int:
    return len(encode(text))

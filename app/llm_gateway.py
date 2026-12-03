"""One gateway in front of every model call (the 'LLM gateway' box):
- routes to the right backend (azure / openai / fake)
- retries with exponential backoff, then falls back to a second model
- logs tokens and latency per call (cost control lives HERE, not in app code)
The fake backend is extractive: it 'answers' by quoting the most relevant
context sentences, with citations — so tests and demos run with no keys."""
import os, re, time

STOP = set("a an and are as at be by can do does for from how i in is it of on or the to was what when where which who why will with you your my".split())

class FakeLLM:
    name = "fake-extractive"
    def complete(self, system, user, temperature=0.1):
        body = user.split("Context:\n", 1)[-1].rsplit("\nQuestion:", 1)[0]
        ctx = []
        for entry in re.split(r"\n(?=\[\d+\] \()", body):
            m = re.match(r"\[(\d+)\] \((.*?)\)\n(.*)", entry, re.S)
            if m:
                ctx.append(m.groups())
        q = (re.search(r"Question:\s*(.*)", user) or [None, ""])[1]
        qw = set(w.strip("?.,'") for w in q.lower().split()) - STOP
        best, bn = None, None
        for n, _src, text in ctx:
            for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
                score = len(qw & set(sent.lower().split()))
                if best is None or score > best[0]:
                    best, bn = (score, sent.strip()), n
        if not best or best[0] < 2:   # needs at least two meaningful shared words
            return "I could not find this in the policy documents."
        return f"{best[1]} [{bn}]"

class OpenAIChat:
    def __init__(self, azure=False):
        from .config import env
        if azure:
            from openai import AzureOpenAI
            self.client = AzureOpenAI(azure_endpoint=env("AZURE_OPENAI_ENDPOINT"),
                                      api_key=env("AZURE_OPENAI_API_KEY"),
                                      api_version=env("AZURE_OPENAI_API_VERSION", "2024-10-21"))
            self.name = env("CHAT_DEPLOYMENT", "gpt-4o-mini")
        else:
            from openai import OpenAI
            self.client = OpenAI(); self.name = "gpt-4o-mini"
    def complete(self, system, user, temperature=0.1):
        r = self.client.chat.completions.create(model=self.name, temperature=temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        return r.choices[0].message.content

class Gateway:
    def __init__(self, primary=None, fallback=None, retries=2):
        backend = os.getenv("LLM_BACKEND", "fake")
        self.primary = primary or (FakeLLM() if backend == "fake" else OpenAIChat(azure=(backend == "azure")))
        self.fallback = fallback
        self.retries = retries
        self.log = []
    def complete(self, system, user, temperature=0.1):
        last = None
        for attempt in range(self.retries + 1):
            try:
                t0 = time.time()
                out = self.primary.complete(system, user, temperature)
                self.log.append({"model": self.primary.name, "ms": int((time.time()-t0)*1000),
                                 "in_chars": len(system)+len(user), "out_chars": len(out)})
                return out
            except Exception as e:
                last = e
                time.sleep(min(2 ** attempt, 8))   # exponential backoff
        if self.fallback:
            return self.fallback.complete(system, user, temperature)
        raise last

_gw = None
def gateway():
    global _gw
    if _gw is None: _gw = Gateway()
    return _gw

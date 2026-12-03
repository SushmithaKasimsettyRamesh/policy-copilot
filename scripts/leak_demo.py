"""Live demo: the cache that bypassed access control.

Run it twice.

  python scripts/leak_demo.py                     # fixed   - no leak
  UNSAFE_CACHE_KEY=1 python scripts/leak_demo.py  # original - leaks

Same question, two users in different access groups. Retrieval filters
documents by group correctly in both runs. The only thing that changes is
the cache key. With the question alone as the key, the second user gets a
cache hit on the first user's answer - retrieval never runs, so the access
filter never runs either.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import access
from app.cache import AnswerCache
from app.ingest import ingest
from app.rag import RagPipeline

UNSAFE = os.getenv("UNSAFE_CACHE_KEY") == "1"
QUESTION = "How far in advance must a vendor contract in Canada be cancelled?"
USER_A = "james"  # legal - allowed to read vendor_contracts_canada
USER_B = "tom"    # support, read-only - not allowed


def sources(result):
    out = set()
    for s in result.get("sources", []):
        out.add(s.get("source") if isinstance(s, dict) else getattr(s, "source", str(s)))
    return sorted(out)


def main():
    cache = AnswerCache()
    store = ingest(verbose=False, cache=cache)
    rag = RagPipeline(store, cache=cache)

    print("=" * 72)
    print("CACHE KEY:", "question only  (the bug)" if UNSAFE else "question + access groups  (fixed)")
    print("QUESTION :", QUESTION)
    print("=" * 72)

    groups_a = access.groups_for(USER_A)
    first = rag.answer(QUESTION, groups_a)
    print(f"\n1. {USER_A}  groups={groups_a}")
    print(f"   cached : {first.get('cached')}")
    print(f"   sources: {sources(first)}")

    groups_b = access.groups_for(USER_B)
    second = rag.answer(QUESTION, groups_b)
    print(f"\n2. {USER_B}  groups={groups_b}")
    print(f"   cached : {second.get('cached')}")
    print(f"   sources: {sources(second)}")

    print("\n" + "-" * 72)
    if second.get("cached") and sources(second) == sources(first):
        print(f"LEAK: {USER_B} was served {USER_A}'s documents from cache.")
        print("      Retrieval was never called, so the access filter never ran.")
    else:
        print(f"NO LEAK: {USER_B} missed the cache and went through retrieval.")
        print("         The access filter ran and returned only what they may read.")
    print("-" * 72)


if __name__ == "__main__":
    main()

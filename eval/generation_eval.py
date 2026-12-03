"""Generation evaluation on top of retrieval: groundedness, answer relevance,
citation correctness. Judge is pluggable: token-overlap judge offline, or an
LLM-as-judge prompt in production (with human spot checks — never trust the
judge or the model's own confidence blindly)."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.ingest import ingest
from app.rag import RagPipeline
from eval.run_eval import load_golden

JUDGE_PROMPT = """Score the ANSWER against the CONTEXT and REFERENCE (0 or 1 each):
grounded: every claim in ANSWER appears in CONTEXT
relevant: ANSWER addresses the QUESTION
citation_ok: each [n] in ANSWER exists in the source list
Return JSON: {"grounded":_, "relevant":_, "citation_ok":_}"""

def overlap_judge(answer, reference, question):
    a, r = set(answer.lower().split()), set(reference.lower().split())
    grounded = len(a & r) / max(len(a), 1)
    q = set(question.lower().split())
    relevant = len(a & q) / max(len(q), 1)
    return {"grounded": grounded, "relevant": relevant}

def evaluate(n=40):
    store = ingest(verbose=False)
    rag = RagPipeline(store)
    golden = load_golden()[:n]
    g_sum = r_sum = cit_ok = found = 0
    for g in golden:
        res = rag.answer(g["question"], ["risk", "legal", "security"])
        ans = res["answer"]
        if "could not find" in ans.lower():
            continue
        found += 1
        j = overlap_judge(ans, g["reference_answer"], g["question"])
        g_sum += j["grounded"]; r_sum += j["relevant"]
        cited = [int(x) for x in re.findall(r"\[(\d+)\]", ans)]
        cit_ok += all(1 <= c <= len(res["sources"]) for c in cited) and bool(cited)
    out = {"answered": found, "of": n,
           "avg_groundedness": round(g_sum / max(found, 1), 3),
           "avg_relevance": round(r_sum / max(found, 1), 3),
           "citation_ok_rate": round(cit_ok / max(found, 1), 3)}
    print(json.dumps(out, indent=1))
    return out

if __name__ == "__main__":
    evaluate()

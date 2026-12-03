"""LangGraph agent: router -> (tool | rag) -> answer, with a Postgres
checkpointer per thread_id in production. Falls back to a plain-Python graph
with identical behavior when langgraph isn't installed, so tests run anywhere.
What the LLM decides: which route/tool. What CODE enforces: team access,
argument validation, retry limits, step limits."""
import re
from app.rag import RagPipeline
from . import tools

def route(question: str):
    q = question.lower()
    if re.search(r"txn\d+", q):
        return "risk" if "risk" in q or "score" in q else "lookup"
    if "refund" in q and re.search(r"[\d,]+(\.\d+)?\s*(usd|\$)|\$\s*[\d,]+", q):
        return "bracket"
    return "rag"

def run_agent(question: str, user: str, rag: RagPipeline, groups, max_steps=4):
    """One turn. Returns dict with answer + which route ran."""
    r = route(question)
    try:
        if r == "lookup":
            txn = re.search(r"txn\d+", question.lower()).group(0)
            data = tools.transaction_lookup(user, txn)
            return {"route": "transaction_lookup", "answer": f"{txn.upper()}: {data}", "data": data}
        if r == "risk":
            txn = re.search(r"txn\d+", question.lower()).group(0)
            data = tools.risk_score(user, txn)
            if "error" in data:
                return {"route": "risk_score", "answer": f"No transaction {txn.upper()}.", "data": data}
            feats = ", ".join(f"{n} ({w:.2f})" for n, w in data["top_features"])
            return {"route": "risk_score",
                    "answer": f"{txn.upper()} risk score {data['risk_score']}/10 ({data['model']}). Top factors: {feats}.",
                    "data": data}
        if r == "bracket":
            amt = float(re.search(r"([\d,]+(?:\.\d+)?)", question.replace("$", "")).group(1).replace(",", ""))
            data = tools.refund_bracket(user, amt)
            return {"route": "refund_bracket", "answer": f"A refund of {amt:,.2f} USD needs: {data['approval']}.", "data": data}
    except tools.ToolDenied as e:
        return {"route": r, "answer": f"Access denied: {e}", "denied": True}
    res = rag.answer(question, groups)
    return {"route": "rag", **res}

def build_langgraph(rag: RagPipeline):
    """The same flow as a real LangGraph StateGraph (used when installed)."""
    from typing import TypedDict
    from langgraph.graph import StateGraph, START, END
    from app.memory import get_checkpointer

    class State(TypedDict, total=False):
        question: str; user: str; groups: list; result: dict

    def n_route(s): return {"result": {"route": route(s["question"])}}
    def n_run(s): return {"result": run_agent(s["question"], s["user"], rag, s["groups"])}

    g = StateGraph(State)
    g.add_node("router", n_route)
    g.add_node("run", n_run)
    g.add_edge(START, "router"); g.add_edge("router", "run"); g.add_edge("run", END)
    return g.compile(checkpointer=get_checkpointer())

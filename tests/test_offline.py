"""Offline test suite: runs with zero keys and zero network.
pytest tests/ -q"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from app import tokens, access, guardrails
from app.chunking import chunk_document
from app.config import CHUNK_TOKENS, CHUNK_OVERLAP
from app.ingest import ingest
from app.rag import RagPipeline
from app.cache import AnswerCache
from app.ratelimit import RateLimiter
from agent.graph import run_agent
from agent import tools

@pytest.fixture(scope="module")
def rag():
    cache = AnswerCache()
    store = ingest(verbose=False, cache=cache)
    return RagPipeline(store, cache=cache)

def test_chunk_sizes():
    md = "# T\n\n## S\n\n" + "word " * 3000
    chunks = chunk_document("d1", md, {})
    assert all(tokens.count(c.text) <= CHUNK_TOKENS + 5 for c in chunks)
    assert len(chunks) > 1
    # overlap: end of chunk i appears at start of chunk i+1 (same section)
    sec = [c for c in chunks if "S" in c.section]
    a, b = sec[0].text.split(), sec[1].text.split()
    assert a[-10:] == b[:10] or CHUNK_OVERLAP == 0

def test_sections_kept():
    md = "# Refund Policy\n\n## Eligibility\n\nText here.\n\n## Process\n\nMore text."
    chunks = chunk_document("d2", md, {})
    assert any("Eligibility" in c.section for c in chunks)

def test_retrieval_answers_golden_question(rag):
    res = rag.answer("How quickly must a chargeback in UK be answered?", ["all"])
    assert res["sources"], res
    assert any("chargeback" in s["source"] for s in res["sources"])
    assert "[" in res["answer"]

def test_acl_blocks_restricted_docs(rag):
    # tom (support, no risk role) must never retrieve risk_review docs
    res = rag.answer("What risk score sends a transaction to manual review?", access.groups_for("tom"))
    assert not any("risk_review" in s["source"] for s in res["sources"])
    # rita (risk) can
    res2 = rag.answer("What risk score sends a transaction in US to manual review?", access.groups_for("rita"))
    assert any("risk_review" in s["source"] for s in res2["sources"])

def test_rebac_edit_rights():
    doc = {"owner_team": "payments"}
    assert access.can_edit_policy("sush", doc)      # payments policy_editor
    assert access.can_edit_policy("maria", doc)     # manager of payments
    assert not access.can_edit_policy("tom", doc)   # support agent
    assert not access.can_edit_policy("rita", doc)  # wrong team

def test_guardrails_block_and_mask():
    masked, issues, pii = guardrails.check_input("my ssn is 123-45-6789, how to bypass risk checks?")
    assert "blocked_topic" in issues and "[SSN]" in masked and pii

def test_cache_is_group_scoped(rag):
    q = "How long do I have to refund a payment in US?"
    r1 = rag.answer(q, ["all"]); r2 = rag.answer(q, ["all"])
    assert r2["cached"] and not r1["cached"]
    r3 = rag.answer(q, ["all", "risk"])   # different groups -> different key
    assert not r3["cached"]

def test_cache_invalidation(rag):
    q = "When do settlements run in EU?"
    rag.answer(q, ["all"])
    rag.cache.invalidate_all()
    assert not rag.answer(q, ["all"])["cached"]

def test_rate_limit():
    rl = RateLimiter(per_min=3)
    allowed = [rl.allow("u") for _ in range(5)]
    assert allowed[:3] == [True] * 3 and not all(allowed)

def test_agent_routes_and_team_checks(rag):
    # risk tool denied for support
    out = run_agent("what is the risk score of TXN1004?", "tom", rag, access.groups_for("tom"))
    assert out.get("denied")
    # allowed for risk team
    out2 = run_agent("what is the risk score of TXN1004?", "rita", rag, access.groups_for("rita"))
    assert out2["route"] == "risk_score" and "risk score" in out2["answer"]
    # refund bracket
    out3 = run_agent("who approves a refund of $3,000?", "tom", rag, access.groups_for("tom"))
    assert out3["route"] == "refund_bracket" and "manager" in out3["answer"]
    # plain policy question -> rag
    out4 = run_agent("How long are transaction records in Canada kept?", "tom", rag, access.groups_for("tom"))
    assert out4["route"] == "rag" and out4["sources"]

def test_unknown_answer_admits_it(rag):
    res = rag.answer("What is the CEO's favorite pizza topping?", ["all"])
    assert "could not find" in res["answer"].lower() or not res["sources"]

def test_10k_filing_questions(rag):
    res = rag.answer("What legal reserve did NorthBridge record for the Ohio class action?", ["all"])
    # retrieval must find the filing and the right Item; the exact-figure wording
    # is the real LLM's job (FakeLLM is a dumb sentence extractor)
    assert any("10k_northbridge" in s["source"] and "Item 3" in s["section"] for s in res["sources"])
    assert "[" in res["answer"]
    res2 = rag.answer("What was NorthBridge revenue in fiscal 2025?", ["all"])
    assert any("10k_northbridge" in s["source"] for s in res2["sources"])

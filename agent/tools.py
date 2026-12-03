"""Agent tools. Each tool CHECKS THE CALLER'S TEAM/ROLE before running —
the 'which team are you on' validation the interviewer asked about: tool
access is enforced in code against the identity store (Postgres in prod),
never by trusting the prompt."""
import random
from app import access

random.seed(3)
_TXN = {f"TXN{1000+i}": {"amount": round(random.uniform(20, 9000), 2),
                         "status": random.choice(["settled", "pending", "failed"]),
                         "region": random.choice(["US", "UK", "EU"]),
                         "risk_score": round(random.uniform(1, 10), 1)} for i in range(50)}

class ToolDenied(Exception):
    pass

def _require(user, allowed_teams, tool):
    team = access.team_of(user)
    if team not in allowed_teams:
        raise ToolDenied(f"{tool}: team '{team}' has no access (needs {allowed_teams})")

def transaction_lookup(user: str, txn_id: str):
    """Look up one transaction. Teams: payments, support, risk."""
    _require(user, {"payments", "support", "risk"}, "transaction_lookup")
    t = _TXN.get(txn_id.upper())
    return {"txn_id": txn_id.upper(), **t} if t else {"error": "not found"}

def risk_score(user: str, txn_id: str):
    """XGBoost risk model scoring service (mocked here; Dockerized REST API on
    Azure ML in production). Teams: risk only."""
    _require(user, {"risk"}, "risk_score")
    t = _TXN.get(txn_id.upper())
    if not t: return {"error": "not found"}
    top = [("velocity_24h", 0.31), ("new_payee", 0.22), ("amount_vs_history", 0.18)]
    return {"txn_id": txn_id.upper(), "risk_score": t["risk_score"],
            "top_features": top, "model": "xgboost-risk-v3"}

def refund_bracket(user: str, amount: float):
    """Refund approval bracket (the 'transaction refund bracket' logic).
    Teams: payments, support."""
    _require(user, {"payments", "support"}, "refund_bracket")
    if amount <= 100: lvl = "auto-approved (agent)"
    elif amount <= 1000: lvl = "support lead approval"
    elif amount <= 5000: lvl = "manager approval"
    else: lvl = "director approval + risk review"
    return {"amount": amount, "approval": lvl}

"""MCP server: exposes the SAME tools over the Model Context Protocol, so any
MCP-capable client (Claude, an internal agent platform) can discover and call
them without a custom integration per tool. Identity still arrives with the
call and the same team checks run — MCP changes the WIRE, not the authz.
Run: pip install mcp && python mcp_server/server.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import tools

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None

def build():
    mcp = FastMCP("policy-copilot")

    @mcp.tool()
    def transaction_lookup(user: str, txn_id: str) -> dict:
        """Look up a transaction by id (teams: payments, support, risk)."""
        return tools.transaction_lookup(user, txn_id)

    @mcp.tool()
    def risk_score(user: str, txn_id: str) -> dict:
        """Get the XGBoost risk score and top features (team: risk)."""
        return tools.risk_score(user, txn_id)

    @mcp.tool()
    def refund_bracket(user: str, amount: float) -> dict:
        """Return the approval level for a refund amount (teams: payments, support)."""
        return tools.refund_bracket(user, amount)

    return mcp

if __name__ == "__main__":
    if FastMCP is None:
        raise SystemExit("pip install mcp")
    build().run()

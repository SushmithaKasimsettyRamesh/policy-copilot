"""Streamlit front end: login-as selector (stand-in for SSO), chat with
citations, per-stage latency trace, and a 'can I edit this policy?' panel.
Run: streamlit run ui/streamlit_app.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import streamlit as st
from app.ingest import ingest
from app.rag import RagPipeline
from app.cache import AnswerCache
from app import access
from agent.graph import run_agent

st.set_page_config(page_title="Policy Copilot", layout="wide")

@st.cache_resource
def boot():
    cache = AnswerCache()
    store = ingest(verbose=False, cache=cache)
    return RagPipeline(store, cache=cache)

rag = boot()
st.sidebar.title("Policy Copilot")
user = st.sidebar.selectbox("Signed in as", ["tom", "sush", "maria", "rita", "daniel", "priya", "james", "alex"])
st.sidebar.caption(f"groups: {', '.join(access.groups_for(user))}")

if "msgs" not in st.session_state: st.session_state.msgs = []
for m in st.session_state.msgs:
    with st.chat_message(m["role"]): st.markdown(m["content"])

q = st.chat_input("Ask about policies, TXN1004, or 'refund of $3,000'...")
if q:
    st.session_state.msgs.append({"role": "user", "content": q})
    with st.chat_message("user"): st.markdown(q)
    res = run_agent(q, user, rag, access.groups_for(user))
    body = res["answer"]
    if res.get("sources"):
        body += "\n\n" + "\n".join(f"- [{s['n']}] {s['source']} / {s['section']}" for s in res["sources"])
    if res.get("trace"):
        body += f"\n\n`route={res.get('route','rag')} | " + " ".join(f"{k}={v}" for k, v in res["trace"].items()) + "`"
    st.session_state.msgs.append({"role": "assistant", "content": body})
    with st.chat_message("assistant"): st.markdown(body)

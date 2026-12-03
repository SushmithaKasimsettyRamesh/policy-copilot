"""Three layers of access control (what the interviewer probed):
1. RBAC  - roles decide WHICH documents you can read (query-time ACL filter).
2. ACL   - a document can name specific people (allow list by username).
3. ReBAC - relationships decide who can CHANGE a policy: you can edit it if
   your team OWNS the document and you are a policy_editor, or if you are the
   MANAGER OF that team. Reading and editing are separate questions.
Identity comes from the gateway (Entra ID in prod); users.yaml stands in."""
import os
import yaml

_USERS = None
def users(path=None):
    global _USERS
    if _USERS is None:
        path = path or os.path.join(os.path.dirname(__file__), "..", "data", "users.yaml")
        with open(path) as f:
            _USERS = yaml.safe_load(f)
    return _USERS

def groups_for(username: str):
    u = users()["users"].get(username)
    if not u:
        return []
    return list({*u.get("roles", []), u.get("team", ""), username} - {""})
    # username itself is a "group": lets a doc ACL name a person directly

def can_read(username, chunk_meta):
    acl = chunk_meta.get("allowed_roles", ["all"])
    g = groups_for(username)
    return "all" in acl or any(x in acl for x in g)

def can_edit_policy(username, doc_meta):
    """ReBAC: owner team's policy_editor, or manager of the owner team."""
    u = users()["users"].get(username)
    if not u:
        return False
    owner = doc_meta.get("owner_team")
    if u.get("team") == owner and "policy_editor" in u.get("roles", []):
        return True
    return users()["teams"].get(owner, {}).get("manager") == username

def team_of(username):
    u = users()["users"].get(username) or {}
    return u.get("team")

"""How ingestion works when documents live in SharePoint (the real company
case). Not runnable without a tenant — kept as the reference implementation.
Flow: Microsoft Graph API -> download changed files -> convert to Markdown
(Azure AI Document Intelligence) -> map SharePoint permissions to allowed_roles
-> same chunk/embed/index path as app/ingest.py. Run on a schedule (nightly
Azure Function or Container Apps job); deletions remove chunks by source id.
Alternative: Azure AI Search's built-in SharePoint indexer, when you don't
need custom chunking."""
import os

GRAPH = "https://graph.microsoft.com/v1.0"

def sync(site_id: str, library: str = "Policies"):
    import requests
    from azure.identity import ClientSecretCredential
    cred = ClientSecretCredential(os.environ["TENANT_ID"], os.environ["CLIENT_ID"],
                                  os.environ["CLIENT_SECRET"])
    token = cred.get_token("https://graph.microsoft.com/.default").token
    h = {"Authorization": f"Bearer {token}"}
    # 1. list files changed since the last sync (delta query keeps it incremental)
    drive = requests.get(f"{GRAPH}/sites/{site_id}/drives", headers=h).json()["value"][0]
    delta = requests.get(f"{GRAPH}/drives/{drive['id']}/root/delta", headers=h).json()
    for item in delta.get("value", []):
        if "file" not in item:
            continue
        # 2. download, 3. read the item's permissions -> allowed_roles,
        # 4. convert to Markdown, 5. chunk/embed/upsert via app.ingest,
        # 6. if item was deleted, delete its chunks by source id.
        print("would sync:", item["name"])

if __name__ == "__main__":
    sync(os.environ.get("SITE_ID", "<site-id>"))

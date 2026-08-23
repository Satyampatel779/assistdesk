"""Create Foundry project connections that hold the MCP server secrets.

The Agent Service rejects sensitive headers inline on MCP tools; the
secret must live in a project connection (CustomKeys), referenced from
the tool via project_connection_id. Each key in the connection's
credentials becomes a request header when the agent calls the server.
"""
import os
import json
import subprocess
import requests
from azure.identity import DefaultAzureCredential

SUB_ID = os.environ["SUB_ID"]
RG = os.environ["RG"]
FOUNDRY_NAME = os.environ["FOUNDRY_NAME"]
PROJECT_NAME = os.environ["PROJECT_NAME"]
API = "2026-05-01"

BASE = (
    f"https://management.azure.com/subscriptions/{SUB_ID}/resourceGroups/{RG}"
    f"/providers/Microsoft.CognitiveServices/accounts/{FOUNDRY_NAME}"
    f"/projects/{PROJECT_NAME}/connections"
)

cred = DefaultAzureCredential()
token = cred.get_token("https://management.azure.com/.default").token
HEADERS = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

CONNECTIONS = [
    {
        "name": "conn-mcp-itsm",
        "target": os.environ["MCP_URL"],
        "keys": {"x-functions-key": os.environ["MCP_KEY"]},
    },
    {
        "name": "conn-kb-search",
        "target": os.environ["KB_MCP_URL"],
        "keys": {"api-key": os.environ["SEARCH_ADMIN_KEY"]},
    },
]

for c in CONNECTIONS:
    body = {
        "properties": {
            "category": "CustomKeys",
            "target": c["target"],
            "authType": "CustomKeys",
            "credentials": {"keys": c["keys"]},
            "isSharedToAll": False,
            "metadata": {},
        }
    }
    r = requests.put(f"{BASE}/{c['name']}?api-version={API}", headers=HEADERS, json=body, timeout=60)
    print(c["name"], "->", r.status_code)
    if r.status_code >= 400:
        print(r.text[:1500])

r = requests.get(f"{BASE}?api-version={API}", headers=HEADERS, timeout=60)
for item in r.json().get("value", []):
    print("connection:", item["name"], "| id:", item["id"])

"""Smoke-test an MCP server over streamable HTTP (initialize, list, call).

Usage:
  python scripts/test_mcp_server.py http://localhost:7071/runtime/webhooks/mcp [key]
"""
import sys
import json
import requests

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:7071/runtime/webhooks/mcp"
KEY = sys.argv[2] if len(sys.argv) > 2 else None

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}
if KEY:
    HEADERS["x-functions-key"] = KEY

session = requests.Session()
_id = 0


def parse_sse(text: str):
    for line in text.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:].strip())
    return json.loads(text)


def rpc(method: str, params: dict | None = None, notify: bool = False):
    global _id
    body = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        body["params"] = params
    if not notify:
        _id += 1
        body["id"] = _id
    r = session.post(URL, headers=HEADERS, json=body, timeout=60)
    sid = r.headers.get("mcp-session-id")
    if sid:
        HEADERS["mcp-session-id"] = sid
    if notify or not r.text.strip():
        return {"status": r.status_code}
    return parse_sse(r.text)


init = rpc("initialize", {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {"name": "assistdesk-smoke", "version": "0.1"},
})
print("initialize ->", json.dumps(init.get("result", init), indent=2)[:500])
rpc("notifications/initialized", {}, notify=True)

tools = rpc("tools/list")
names = [t["name"] for t in tools.get("result", {}).get("tools", [])]
print("\ntools/list ->", names)

call = rpc("tools/call", {
    "name": "create_ticket",
    "arguments": {
        "summary": "Smoke test ticket",
        "description": "Created by test_mcp_server.py to verify the MCP pipeline.",
        "queue": "GENERAL",
        "priority": "low",
        "requester_email": "smoke@example.com",
    },
})
print("\ntools/call create_ticket ->", json.dumps(call.get("result", call), indent=2)[:800])

ticket_id = None
try:
    content = call["result"]["content"][0]["text"]
    ticket_id = json.loads(content).get("ticket_id")
except Exception:
    pass

if ticket_id:
    status = rpc("tools/call", {"name": "get_ticket_status", "arguments": {"ticket_id": ticket_id}})
    print("\ntools/call get_ticket_status ->", json.dumps(status.get("result", status), indent=2)[:600])

asset = rpc("tools/call", {"name": "lookup_asset_entitlement", "arguments": {"asset_tag": "LT-4471"}})
print("\ntools/call lookup_asset_entitlement(LT-4471) ->", json.dumps(asset.get("result", asset), indent=2)[:600])

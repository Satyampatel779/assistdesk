"""Sanity-check the knowledge base before wiring it into an agent."""
import os
import json
import time
import requests
from azure.identity import DefaultAzureCredential

SEARCH_ENDPOINT = os.environ["SEARCH_ENDPOINT"]
KB_NAME = os.environ["KNOWLEDGE_BASE_NAME"]
API_VERSION = "2026-05-01-preview"

credential = DefaultAzureCredential()
token = credential.get_token("https://search.azure.com/.default").token

QUESTIONS = [
    "My VPN keeps disconnecting after a minute, what should I check?",
    "Can I get a new laptop early if mine is broken?",
    "What is the escalation path for VPN issues?",
    "What is the policy for using VPN while travelling internationally?",  # unanswerable
]


def retrieve(question: str):
    url = f"{SEARCH_ENDPOINT}/knowledgebases('{KB_NAME}')/retrieve?api-version={API_VERSION}"
    body = {
        "messages": [{"role": "user", "content": [{"type": "text", "text": question}]}],
    }
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=body,
        timeout=90,
    )
    r.raise_for_status()
    return r.json()


def summarize(result: dict) -> str:
    """Compact view: response text lengths + reference docs, not full dumps."""
    out = []
    for part in result.get("response", []):
        for c in part.get("content", []):
            text = c.get("text", "")
            out.append(f"  response text ({len(text)} chars): {text[:400]}")
    refs = result.get("references", [])
    out.append(f"  references: {len(refs)}")
    for ref in refs[:6]:
        blob = ref.get("blobUrl") or ref.get("docKey") or ref.get("id")
        out.append(f"    - {ref.get('type','?')} {blob}")
    acts = result.get("activity", [])
    for a in acts:
        if a.get("type", "").endswith("SearchActivityRecord") or "search" in a.get("type", "").lower():
            out.append(f"  activity: query={a.get('query',{}).get('search','')!r} count={a.get('count')}")
    return "\n".join(out)


if __name__ == "__main__":
    for q in QUESTIONS:
        print("\n" + "=" * 70)
        print("Q:", q)
        t0 = time.time()
        try:
            result = retrieve(q)
            elapsed = time.time() - t0
            print(f"latency: {elapsed:.2f}s")
            print(summarize(result))
        except requests.HTTPError as e:
            print("ERROR:", e.response.status_code, e.response.text[:1500])
        except Exception as e:
            print("ERROR:", e)

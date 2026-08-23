"""Create the Foundry IQ knowledge base (Azure AI Search) for AssistDesk.

Creates:
  1. A blob knowledge source over the `knowledge` container, authenticated
     with the search service's managed identity, embedding with
     text-embedding-3-large.
  2. A knowledge base `kb-assistdesk` over that source with medium
     retrieval reasoning effort.

Discovered API surface (2026-05-01-preview via service $metadata):
  PUT  {endpoint}/knowledgesources('{name}')
  PUT  {endpoint}/knowledgebases('{name}')
  GET  {endpoint}/knowledgesources('{name}')/status
"""
import os
import sys
import json
import time
import requests
from azure.identity import DefaultAzureCredential

SEARCH_ENDPOINT = os.environ["SEARCH_ENDPOINT"]
API_VERSION = "2026-05-01-preview"
SUB_ID = os.environ["SUB_ID"]
RG = os.environ["RG"]
STORAGE_NAME = os.environ["STORAGE_NAME"]
FOUNDRY_NAME = os.environ["FOUNDRY_NAME"]
EMBED_MODEL = os.environ["EMBED_MODEL"]
CHAT_MODEL = os.environ["CHAT_MODEL"]
KB_NAME = os.environ["KNOWLEDGE_BASE_NAME"]
KS_NAME = "ks-assistdesk-docs"

OPENAI_RESOURCE_URI = f"https://{FOUNDRY_NAME}.openai.azure.com"
STORAGE_RESOURCE_ID = (
    f"ResourceId=/subscriptions/{SUB_ID}/resourceGroups/{RG}"
    f"/providers/Microsoft.Storage/storageAccounts/{STORAGE_NAME};"
)

credential = DefaultAzureCredential()


def headers():
    token = credential.get_token("https://search.azure.com/.default").token
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def put(path: str, body: dict):
    url = f"{SEARCH_ENDPOINT}/{path}?api-version={API_VERSION}"
    r = requests.put(url, headers=headers(), json=body, timeout=120)
    if r.status_code >= 400:
        print(f"PUT {path} -> {r.status_code}")
        print(r.text[:3000])
        sys.exit(1)
    print(f"PUT {path} -> {r.status_code}")
    return r.json() if r.text else {}


def get(path: str):
    url = f"{SEARCH_ENDPOINT}/{path}?api-version={API_VERSION}"
    r = requests.get(url, headers=headers(), timeout=60)
    return r


def main():
    knowledge_source = {
        "name": KS_NAME,
        "kind": "azureBlob",
        "description": "AssistDesk IT policy and runbook documents (markdown, blob container `knowledge`)",
        "azureBlobParameters": {
            "connectionString": STORAGE_RESOURCE_ID,
            "containerName": "knowledge",
            "ingestionParameters": {
                "embeddingModel": {
                    "kind": "azureOpenAI",
                    "azureOpenAIParameters": {
                        "resourceUri": OPENAI_RESOURCE_URI,
                        "deploymentId": EMBED_MODEL,
                        "modelName": EMBED_MODEL,
                    },
                },
                "disableImageVerbalization": True,
            },
        },
    }
    put(f"knowledgesources('{KS_NAME}')", knowledge_source)

    print("Waiting for ingestion", end="", flush=True)
    deadline = time.time() + 1200
    last = None
    while time.time() < deadline:
        r = get(f"knowledgesources('{KS_NAME}')/status")
        if r.status_code == 200:
            s = r.json()
            last = s
            sync = s.get("synchronizationStatus") or s.get("status")
            state = (s.get("currentSynchronizationState") or {})
            done = (s.get("lastSynchronizationState") or {})
            if done.get("endTime") and (done.get("itemsUpdatesProcessed") or 0) > 0:
                print(f"\nIngestion complete: {done.get('itemsUpdatesProcessed')} items, "
                      f"{done.get('itemsUpdatesFailed', 0)} failed, status={sync}")
                break
            print(".", end="", flush=True)
        else:
            print(f"\n(status endpoint {r.status_code}: {r.text[:300]})")
        time.sleep(15)
    else:
        print("\nTimed out waiting; last status:")
        print(json.dumps(last, indent=2)[:2000])

    knowledge_base = {
        "name": KB_NAME,
        "description": "AssistDesk grounded knowledge base over IT policies and runbooks",
        "knowledgeSources": [{"name": KS_NAME}],
        "models": [
            {
                "kind": "azureOpenAI",
                "azureOpenAIParameters": {
                    "resourceUri": OPENAI_RESOURCE_URI,
                    "deploymentId": CHAT_MODEL,
                    "modelName": CHAT_MODEL,
                },
            }
        ],
        "retrievalReasoningEffort": {"kind": "medium"},
        "outputMode": "extractiveData",
    }
    put(f"knowledgebases('{KB_NAME}')", knowledge_base)
    print("Knowledge base ready:", KB_NAME)


if __name__ == "__main__":
    main()

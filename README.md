# AssistDesk

Grounded IT support agent on the Microsoft AI stack.

## Architecture

Microsoft Foundry (Agent Service) · Foundry IQ / Azure AI Search ·
Azure Functions (MCP server + orchestrator) · Azure OpenAI ·
Azure AI Content Safety · Azure AI Language · Application Insights

```
User ──► Streamlit UI ──► Azure Function "orchestrator" (HTTP)
                             │  Content Safety screen
                             │  Language: sentiment + PII
                             ▼
                          Foundry Agent Service (gpt-4.1-mini)
                             │                    │
              Foundry IQ knowledge base     Azure Functions MCP server
              (Azure AI Search, agentic     create_ticket · get_ticket_status
               retrieval over blob docs)    lookup_asset_entitlement
                             │                    │
                     Azure Blob Storage     Azure Table Storage
```

Both the knowledge base and the ITSM tools attach to the agent over **MCP**.
Secrets never appear in the agent definition: they live in Foundry project
connections (`conn-mcp-itsm`, `conn-kb-search`) referenced by connection id.

## Why

Enterprise support agents fail in a specific way: they answer confidently
when they shouldn't. This project treats refusal accuracy as a
first-class metric alongside answer quality.

## Results

Measured on 2026-08-22 against the deployed stack (26-case golden set,
`evaluation/run_eval.py`, deterministic assertions):

- **Correct refusal rate: 6/6 (100%)** on unanswerable questions —
  the metric this project treats as first-class
- Overall pass rate: 23/26 (88%; gate threshold 85%)
- Content accuracy: 20/20 on answerable questions
- Source citation (doc_id) present: 15/18 knowledge-base answers
  (3 stochastic misses of the Sources line — known gpt-4.1-mini
  formatting variance; inline reference markers are sanitized
  deterministically in the orchestrator)
- Mean end-to-end latency 7.6 s; P95 11.3 s (safety screen + sentiment +
  PII + agentic retrieval at medium reasoning effort + generation)
- Retrieval-only latency (knowledge base `retrieve`): 4.3–6.5 s

## Design decisions

- Structured systems (tools) are authoritative for entitlement;
  documents are authoritative for procedure. The same policy exception
  (field engineering's 3-year laptop cycle) is deliberately planted in
  both the knowledge base and the asset tool to prove the routing works.
- Content safety fails open; agent failure fails closed.
- PII logged by category, never by value.
- Deployment gated on evaluation regression (`evaluation/run_eval.py`
  exits non-zero below the quality threshold).
- Managed identity and RBAC end to end in the retrieval path: the search
  service reads blobs and calls the embedding model with its own identity.

## Layout

| Path | What |
|---|---|
| `data/knowledge/` | 11 markdown policy/runbook docs with YAML frontmatter |
| `scripts/create_knowledge_base.py` | Foundry IQ knowledge source + knowledge base (REST) |
| `scripts/test_retrieval.py` | Retrieval sanity check — run before building the agent |
| `functions_mcp/` | MCP tool server (Azure Functions, `@app.mcp_tool()`) |
| `functions_orchestrator/` | Safety/sentiment/PII pipeline in front of the agent |
| `agent/create_agent.py` | Agent definition (azure-ai-projects 2.x) |
| `agent/chat.py` | CLI chat + `--test` scripted scenarios |
| `app/streamlit_app.py` | Demo UI with live pipeline trace sidebar |
| `evaluation/` | Golden test set + deterministic eval harness |
| `scripts/appinsights-queries.kusto` | Latency/tracing queries for the demo |

## Run it

See [docs/SETUP.md](docs/SETUP.md).

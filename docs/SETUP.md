# Setup

Everything was built with Azure CLI + REST + Python (no portal steps).
Region: `eastus2` (AI Search in `eastus` due to regional capacity).

## Prerequisites

- Azure CLI ≥ 2.67, Functions Core Tools v4, azd, Python 3.11, Azurite
- Pay-as-you-go subscription (trial subs often have zero model quota)
- Owner rights (role assignments are required)

## Environment

All resource names/endpoints/keys live in `env.azure.ps1` (gitignored).
Dot-source it in every shell: `. .\env.azure.ps1`. Python scripts read
the same values from environment variables; also set `SUB_ID`:

```powershell
. .\env.azure.ps1
$env:SUB_ID = az account show --query id -o tsv
```

## Order of operations

1. **Provision** — resource group, Foundry account (`kind AIServices`,
   `--custom-domain`, `--assign-identity`), Foundry project (ARM PUT on
   `accounts/{a}/projects/{p}`), model deployments (`gpt-4.1-mini`,
   `text-embedding-3-large`), AI Search Basic + semantic ranker, storage
   (container `knowledge`, table `tickets`), Key Vault, App Insights,
   classic AI Services resource, then **all RBAC assignments** (§3.9 of
   the build guide). RBAC propagation takes 2–10 minutes.
2. **Knowledge** — `az storage blob upload-batch` the docs, then
   `python scripts/create_knowledge_base.py`, then verify with
   `python scripts/test_retrieval.py`. Do not proceed if retrieval is bad.
3. **MCP server** — `functions_mcp/`: test locally (Azurite +
   `func start`, then `python scripts/test_mcp_server.py`), deploy with
   `func azure functionapp publish`, fetch `systemKeys.mcp_extension`.
4. **Connections + agent** — `python scripts/create_connections.py`
   (secrets go in project connections, never in tool headers), then
   `python agent/create_agent.py`, then `python agent/chat.py --test`.
5. **Orchestrator** — `functions_orchestrator/`, deploy, grant its
   managed identity `Cognitive Services User` (both AI resources) and
   `Foundry User` (Foundry account). Content Safety is served by the
   AIServices-kind resource, not the classic multi-service one.
6. **UI** — `streamlit run app/streamlit_app.py` (needs `ORCH_URL`,
   `ORCH_KEY` in the environment).
7. **Eval** — `python evaluation/run_eval.py`; writes
   `evaluation/results.json` and enforces the quality gate.

## Platform-drift notes (August 2026)

- `azure-ai-projects` 2.x: agents are created with
  `agents.create_version(agent_name, definition=PromptAgentDefinition(...))`;
  invocation is the OpenAI Responses API with
  `extra_body={"agent_reference": {"type": "agent_reference", "name": ...}}`.
- Foundry IQ knowledge bases attach to agents as **MCP servers**:
  `{search}/knowledgebases/{kb}/mcp?api-version=2026-05-01-preview`.
- The Agent Service rejects sensitive headers on MCP tools; use project
  connections (`CustomKeys`) + `project_connection_id`.
- `azure-functions` ≥ 1.25 ships `@app.mcp_tool()`; the MCP extension
  lives in the **Experimental** extension bundle.

## Teardown

```powershell
az group delete --name rg-assistdesk --yes --no-wait
```

Record the demo, export eval results and App Insights queries first.

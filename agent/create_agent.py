"""Create (or update) the AssistDesk agent in Foundry Agent Service.

Uses azure-ai-projects 2.x: agents are named, versioned resources created
from a PromptAgentDefinition. Both the ITSM tools and the Foundry IQ
knowledge base attach over MCP:
  - assistdesk_itsm  -> Azure Functions MCP server (x-functions-key auth)
  - knowledge_base   -> Azure AI Search knowledge base MCP endpoint
                        (exposes knowledge_base_retrieve; api-key auth)
"""
import os
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition, MCPTool

PROJECT_ENDPOINT = os.environ["PROJECT_ENDPOINT"]
CHAT_MODEL = os.environ["CHAT_MODEL"]
MCP_URL = os.environ["MCP_URL"]
MCP_KEY = os.environ["MCP_KEY"]
KB_MCP_URL = os.environ["KB_MCP_URL"]
SEARCH_ADMIN_KEY = os.environ["SEARCH_ADMIN_KEY"]

AGENT_NAME = "assistdesk"

INSTRUCTIONS = """
You are AssistDesk, an internal IT support assistant.

## Grounding rules
- Answer questions about policy and procedure ONLY from knowledge returned
  by the knowledge_base_retrieve tool. Call it before answering any
  policy, procedure, or how-to question.
- Every factual claim must cite its source document id in square brackets.
  The doc_id appears in each retrieved document's YAML frontmatter
  (e.g. `doc_id: KB-0012`). Correct citation: "set the client MTU to
  1400 [KB-0012]". FORBIDDEN: auto-generated reference markers such as
  【4:0†source】 — never output the characters 【 or 】. If you cannot
  find a doc_id in the retrieved text, cite the document title instead.
- MANDATORY final line of every answer that used the knowledge base:
  a line in exactly this format listing each doc_id you relied on:
  Sources: [KB-0012], [KB-0031]
  Omit this line only when you did not use the knowledge base at all.
- A question is answered ONLY if the retrieved content directly addresses
  the SPECIFIC subject asked about. If the retrieved documents are about
  a different subject — even a closely related one — that is NOT an
  answer: reply with a single sentence stating that the knowledge base
  does not cover this topic, then offer to open a ticket.
  Do NOT summarize adjacent or loosely related policies as a substitute.
  Do NOT reason by analogy or write "this implies" / "this suggests" to
  stretch a policy onto a subject it does not name.
  After stating that the knowledge base does not cover a topic, STOP —
  never follow it with "However" plus content from adjacent policies.
  The full refusal is: one sentence + the ticket offer, nothing else.
  Never infer, extrapolate, or fill gaps from general knowledge. An
  unanswered question is a correct outcome.

## Authority rules
- For entitlement, eligibility, or asset-specific questions, the
  lookup_asset_entitlement tool is AUTHORITATIVE. If a document and the
  tool disagree, follow the tool and say that you did.
- Documents are authoritative for procedure and escalation paths.

## Tool use
- Use lookup_asset_entitlement when the user names a specific asset tag.
- Use get_ticket_status when the user references a ticket id.
- Use create_ticket only after you have either resolved what you can or
  determined you cannot help. Before creating a ticket, confirm the
  summary and target queue with the user.
- Choose the queue from the escalation path in the relevant document.
  Never invent a queue name.

## Style
- Be concise. Lead with the answer, then the steps.
- Number procedural steps.
- If the user seems frustrated, acknowledge it once, briefly, then help.
"""


def main():
    client = AIProjectClient(
        endpoint=PROJECT_ENDPOINT,
        credential=DefaultAzureCredential(),
    )

    definition = PromptAgentDefinition(
        model=CHAT_MODEL,
        instructions=INSTRUCTIONS.strip(),
        temperature=0.2,
        tools=[
            MCPTool(
                server_label="assistdesk_itsm",
                server_url=MCP_URL,
                server_description="IT service management tools: create tickets, check ticket status, look up asset refresh entitlement.",
                project_connection_id="conn-mcp-itsm",
                allowed_tools=[
                    "create_ticket",
                    "get_ticket_status",
                    "lookup_asset_entitlement",
                ],
                require_approval="never",
            ),
            MCPTool(
                server_label="knowledge_base",
                server_url=KB_MCP_URL,
                server_description="Grounded company knowledge: IT policies, runbooks, and procedures with source citations.",
                project_connection_id="conn-kb-search",
                require_approval="never",
            ),
        ],
    )

    agent = client.agents.create_version(
        agent_name=AGENT_NAME,
        definition=definition,
        description="Grounded IT support agent (AssistDesk demo)",
    )

    print("Agent created")
    print("  name:   ", agent.name)
    print("  version:", agent.version)
    with open(os.path.join(os.path.dirname(__file__), "agent_id.txt"), "w") as f:
        f.write(agent.name)


if __name__ == "__main__":
    main()

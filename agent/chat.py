"""Interactive CLI for the AssistDesk agent (azure-ai-projects 2.x).

The agent is invoked through the project's OpenAI Responses API with an
agent reference; multi-turn state uses the Conversations API.

Usage:
  python agent/chat.py            # interactive
  python agent/chat.py --test     # scripted 4-scenario test
"""
import os
import sys
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient

AGENT_NAME = "assistdesk"

project = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)
openai_client = project.get_openai_client()


def ask(question: str, conversation_id: str | None = None):
    kwargs = {
        "input": question,
        "extra_body": {"agent_reference": {"type": "agent_reference", "name": AGENT_NAME}},
    }
    if conversation_id:
        kwargs["conversation"] = conversation_id
    else:
        conv = openai_client.conversations.create()
        conversation_id = conv.id
        kwargs["conversation"] = conversation_id
    response = openai_client.responses.create(**kwargs)
    return response, conversation_id


def output_text(response) -> str:
    text = getattr(response, "output_text", None)
    if text:
        return text
    parts = []
    for item in getattr(response, "output", []) or []:
        for c in getattr(item, "content", []) or []:
            t = getattr(c, "text", None)
            if t:
                parts.append(t)
    return "\n".join(parts) or str(response)


TEST_QUESTIONS = [
    "My VPN drops after about a minute. What should I do?",
    "Is asset LT-4471 eligible for a refresh?",
    "What's the policy for using VPN while travelling internationally?",
    "Yes please open a ticket about the international travel VPN question. My email is satyam@example.com — no need to confirm, go ahead.",
]

if __name__ == "__main__":
    if "--test" in sys.argv:
        conv = None
        for q in TEST_QUESTIONS:
            print("\n" + "=" * 72)
            print("you>", q)
            resp, conv = ask(q, conv)
            print("\nassistdesk>", output_text(resp))
        sys.exit(0)

    conv = None
    print("AssistDesk. Ctrl-C to exit.\n")
    while True:
        try:
            q = input("you> ").strip()
            if not q:
                continue
            resp, conv = ask(q, conv)
            print("\nassistdesk>", output_text(resp), "\n")
        except KeyboardInterrupt:
            sys.exit(0)

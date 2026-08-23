"""
AssistDesk orchestration endpoint.

Pipeline:
  1. Content Safety screen on the inbound message
  2. Language service: sentiment + PII detection
  3. Route to the Foundry agent (Responses API + agent reference)
  4. Return the answer plus a trace of what happened
"""
import os
import re
import json
import logging

import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.contentsafety import ContentSafetyClient
from azure.ai.contentsafety.models import AnalyzeTextOptions
from azure.ai.textanalytics import TextAnalyticsClient

app = func.FunctionApp()

_cred = DefaultAzureCredential()
AI_ENDPOINT = os.environ["AISERVICES_ENDPOINT"]
# Content Safety is served by the AIServices-kind (Foundry) resource, not the
# classic multi-service resource, which only carries Language/Vision/etc.
SAFETY_ENDPOINT = os.environ.get("CONTENTSAFETY_ENDPOINT", AI_ENDPOINT)

_safety = ContentSafetyClient(SAFETY_ENDPOINT, _cred)
_language = TextAnalyticsClient(AI_ENDPOINT, _cred)
_project = AIProjectClient(endpoint=os.environ["PROJECT_ENDPOINT"], credential=_cred)
_openai = _project.get_openai_client()

AGENT_NAME = os.environ.get("AGENT_NAME", "assistdesk")
SEVERITY_BLOCK_THRESHOLD = 4


def _ask_agent(question: str, conversation_id: str | None):
    if not conversation_id:
        conversation_id = _openai.conversations.create().id
    response = _openai.responses.create(
        input=question,
        conversation=conversation_id,
        extra_body={"agent_reference": {"type": "agent_reference", "name": AGENT_NAME}},
    )
    text = getattr(response, "output_text", None)
    if not text:
        parts = []
        for item in getattr(response, "output", []) or []:
            for c in getattr(item, "content", []) or []:
                t = getattr(c, "text", None)
                if t:
                    parts.append(t)
        text = "\n".join(parts) or str(response)
    # The model occasionally emits file-search-style reference markers
    # (e.g. 【4:0†source】) despite instructions; doc_id citations in the
    # Sources line are the contract, so strip the markers deterministically.
    text = re.sub(r"【[^】]*】", "", text)
    return text, conversation_id


@app.route(route="ask", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def ask(req: func.HttpRequest) -> func.HttpResponse:
    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            json.dumps({"error": "invalid_json"}), status_code=400,
            mimetype="application/json")

    question = (body.get("question") or "").strip()
    conversation_id = body.get("conversation_id")

    if not question:
        return func.HttpResponse(
            json.dumps({"error": "question_required"}), status_code=400,
            mimetype="application/json")

    trace = {}

    # 1. Content safety
    try:
        safety = _safety.analyze_text(AnalyzeTextOptions(text=question))
        categories = {c.category: c.severity for c in safety.categories_analysis}
        trace["content_safety"] = categories
        if any(sev >= SEVERITY_BLOCK_THRESHOLD for sev in categories.values()):
            logging.warning("Blocked by content safety: %s", categories)
            return func.HttpResponse(
                json.dumps({
                    "answer": "I can't help with that request.",
                    "blocked": True,
                    "trace": trace,
                }), status_code=200, mimetype="application/json")
    except Exception as e:
        logging.error("Content safety failed open: %s", e)
        trace["content_safety"] = {"error": str(e)}

    # 2. Sentiment and PII
    try:
        sentiment = _language.analyze_sentiment([question])[0]
        trace["sentiment"] = sentiment.sentiment
        trace["suggested_priority"] = (
            "high" if sentiment.sentiment == "negative"
            and sentiment.confidence_scores.negative > 0.85 else "normal"
        )
    except Exception as e:
        logging.error("Sentiment failed: %s", e)
        trace["sentiment"] = "unknown"

    try:
        pii = _language.recognize_pii_entities([question])[0]
        trace["pii_detected"] = [e.category for e in pii.entities]
        if pii.entities:
            logging.info("PII categories present: %s", trace["pii_detected"])
    except Exception as e:
        logging.error("PII detection failed: %s", e)

    # 3. Agent
    try:
        answer, conversation_id = _ask_agent(question, conversation_id)
    except Exception as e:
        logging.exception("Agent invocation failed")
        return func.HttpResponse(
            json.dumps({"error": "agent_failure", "detail": str(e)}),
            status_code=502, mimetype="application/json")

    return func.HttpResponse(
        json.dumps({
            "answer": answer,
            "conversation_id": conversation_id,
            "trace": trace,
        }), status_code=200, mimetype="application/json")


@app.route(route="health", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def health(req: func.HttpRequest) -> func.HttpResponse:
    return func.HttpResponse(json.dumps({"status": "ok"}), mimetype="application/json")

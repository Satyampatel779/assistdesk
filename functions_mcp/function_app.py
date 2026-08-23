"""
AssistDesk MCP tool server.

Exposes IT service-management operations as MCP tools so a Foundry agent
can take real actions instead of only answering questions.

Tools:
  create_ticket             - open a support ticket
  get_ticket_status         - look up an existing ticket
  lookup_asset_entitlement  - check refresh eligibility for a device
"""
import os
import json
import uuid
import logging
from datetime import datetime, timezone, timedelta

import azure.functions as func
from azure.data.tables import TableServiceClient

app = func.FunctionApp()

TABLE_NAME = os.environ.get("TICKETS_TABLE_NAME", "tickets")
VALID_QUEUES = {"NET-2", "ASSET-1", "ACCESS-1", "GENERAL"}
VALID_PRIORITIES = {"low", "normal", "high", "critical"}


def _table_client():
    conn = os.environ["TICKETS_TABLE_CONN"]
    svc = TableServiceClient.from_connection_string(conn)
    try:
        svc.create_table(TABLE_NAME)
    except Exception:
        pass  # already exists
    return svc.get_table_client(TABLE_NAME)


@app.mcp_tool()
def create_ticket(
    summary: str,
    description: str,
    queue: str = "GENERAL",
    priority: str = "normal",
    requester_email: str = "unknown@example.com",
) -> str:
    """Create an IT support ticket.

    Args:
        summary: One-line summary of the issue.
        description: Full description including any diagnostic steps already taken.
        queue: Target queue. One of NET-2, ASSET-1, ACCESS-1, GENERAL.
        priority: One of low, normal, high, critical.
        requester_email: Email address of the person reporting the issue.

    Returns:
        JSON with the created ticket id, queue, priority, and SLA target.
    """
    if queue not in VALID_QUEUES:
        return json.dumps({
            "error": "invalid_queue",
            "message": f"queue must be one of {sorted(VALID_QUEUES)}",
        })
    if priority not in VALID_PRIORITIES:
        return json.dumps({
            "error": "invalid_priority",
            "message": f"priority must be one of {sorted(VALID_PRIORITIES)}",
        })

    ticket_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc)
    sla_hours = {"critical": 1, "high": 4, "normal": 24, "low": 72}[priority]

    entity = {
        "PartitionKey": queue,
        "RowKey": ticket_id,
        "summary": summary[:500],
        "description": description[:4000],
        "priority": priority,
        "status": "open",
        "requester_email": requester_email,
        "created_utc": now.isoformat(),
        "sla_target_utc": (now + timedelta(hours=sla_hours)).isoformat(),
    }

    _table_client().create_entity(entity)
    logging.info("Created ticket %s in queue %s", ticket_id, queue)

    return json.dumps({
        "ticket_id": ticket_id,
        "queue": queue,
        "priority": priority,
        "status": "open",
        "sla_target_utc": entity["sla_target_utc"],
        "message": f"Ticket {ticket_id} created in {queue}.",
    })


@app.mcp_tool()
def get_ticket_status(ticket_id: str) -> str:
    """Retrieve the current status of an existing support ticket.

    Args:
        ticket_id: The ticket identifier, for example TKT-1A2B3C4D.

    Returns:
        JSON with the ticket's status and details, or an error if not found.
    """
    client = _table_client()
    results = list(client.query_entities(f"RowKey eq '{ticket_id}'"))
    if not results:
        return json.dumps({
            "error": "not_found",
            "message": f"No ticket found with id {ticket_id}.",
        })
    t = results[0]
    return json.dumps({
        "ticket_id": t["RowKey"],
        "queue": t["PartitionKey"],
        "status": t.get("status"),
        "priority": t.get("priority"),
        "summary": t.get("summary"),
        "created_utc": t.get("created_utc"),
        "sla_target_utc": t.get("sla_target_utc"),
    })


# Mock asset inventory. In production this would call a real CMDB/ITAM API.
_ASSET_DB = {
    "LT-4471": {"type": "laptop", "purchased": "2021-03-14", "assigned_to": "field_engineering"},
    "LT-9902": {"type": "laptop", "purchased": "2024-11-02", "assigned_to": "corporate"},
    "DT-1180": {"type": "desktop", "purchased": "2020-01-20", "assigned_to": "corporate"},
    "MB-3345": {"type": "mobile", "purchased": "2023-06-30", "assigned_to": "corporate"},
}

# Refresh cycle in years, by device type and staff category.
_CYCLES = {
    ("laptop", "corporate"): 4,
    ("laptop", "field_engineering"): 3,
    ("desktop", "corporate"): 5,
    ("mobile", "corporate"): 3,
}


@app.mcp_tool()
def lookup_asset_entitlement(asset_tag: str) -> str:
    """Check whether a device is eligible for hardware refresh.

    Args:
        asset_tag: The asset tag, for example LT-4471.

    Returns:
        JSON describing eligibility, the applicable refresh cycle,
        and the device age in years.
    """
    asset = _ASSET_DB.get(asset_tag.upper())
    if not asset:
        return json.dumps({
            "error": "not_found",
            "message": f"No asset found with tag {asset_tag}.",
        })

    purchased = datetime.fromisoformat(asset["purchased"]).replace(tzinfo=timezone.utc)
    age_years = (datetime.now(timezone.utc) - purchased).days / 365.25
    cycle = _CYCLES.get((asset["type"], asset["assigned_to"]), 4)

    return json.dumps({
        "asset_tag": asset_tag.upper(),
        "device_type": asset["type"],
        "staff_category": asset["assigned_to"],
        "purchased": asset["purchased"],
        "age_years": round(age_years, 1),
        "refresh_cycle_years": cycle,
        "eligible_for_refresh": age_years >= cycle,
        "note": (
            "Field engineering laptops follow a 3-year cycle per the "
            "field engineering addendum, which overrides the standard 4-year policy."
        ) if asset["assigned_to"] == "field_engineering" else None,
    })

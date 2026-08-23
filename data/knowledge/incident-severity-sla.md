---
title: Incident Severity Definitions and SLAs
doc_id: KB-0025
category: Service Management
audience: IT Support Tier 1
last_reviewed: 2026-07-20
owner: IT Service Management
---

# Incident Severity Definitions and SLAs

## Severity levels

### Critical
A production system is down for multiple teams, or a security
incident is in progress. Response target: 1 hour, around the clock.
Critical incidents page the on-call engineer.

### High
A production system is degraded, or a single user is completely
unable to work with no workaround. Response target: 4 business hours.

### Normal
Standard requests and single-user issues with a workaround.
Response target: 24 business hours.

### Low
Cosmetic issues, questions, and future-dated requests.
Response target: 72 business hours.

## Rules of use
1. Severity reflects business impact, not user seniority.
2. A frustrated user does not automatically raise severity, but
   repeated tickets for the same unresolved issue do.
3. Security-related incidents are never set below high.
4. Severity can be raised at any time; lowering severity requires
   the requester's agreement noted in the ticket.

## Queue routing summary
- Network and connectivity: NET-2
- Hardware and asset entitlement: ASSET-1
- Identity, access, and MFA: ACCESS-1
- Everything else, including software requests: GENERAL

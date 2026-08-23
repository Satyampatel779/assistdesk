---
title: Password and MFA Reset Procedures
doc_id: KB-0007
category: Identity and Access
audience: IT Support Tier 1
last_reviewed: 2026-07-03
owner: Identity and Access Management
---

# Password and MFA Reset Procedures

## Scope
Applies to corporate directory accounts. Does not apply to
privileged (admin) accounts, which follow the privileged access
procedure owned by the Security team.

## Symptom: User forgot their password

### Resolution steps
1. Direct the user to the self-service reset portal first. Self-service
   reset requires the user to have MFA enrolled.
2. If self-service fails or the user is not enrolled in MFA, verify
   identity with two of: employee ID, manager name, and a callback to
   the phone number on the HR record.
3. Issue a temporary password valid for 8 hours. The user must change
   it at first sign-in.

## Symptom: User lost their MFA device

### Resolution steps
1. Verify identity using the two-factor identity check above. A lost
   MFA device always requires the callback step.
2. Remove the lost device's authenticator registration.
3. Send an MFA re-enrollment link. The link expires in 24 hours.
4. If the device was corporate-issued and lost off-site, open a
   security incident ticket in addition to the access ticket.

### Escalation
Identity verification failures or suspected account compromise
escalate to queue ACCESS-1 with priority high. Target response: 4
business hours.

## Account lockouts
Accounts lock after 10 failed attempts within 15 minutes. Locks
self-clear after 30 minutes. Repeated lockouts within one day
suggest a stale credential cached on a device or a scripted process
using an old password.

---
title: New Staff IT Onboarding Checklist
doc_id: KB-0003
category: Onboarding
audience: IT Support Tier 1
last_reviewed: 2026-05-28
owner: IT Service Management
---

# New Staff IT Onboarding Checklist

## Timeline
IT onboarding starts when HR marks the hire record complete, at
least 5 business days before the start date. Late notice from HR is
the most common cause of day-one failures.

## Before day one
1. Directory account created automatically from the HR record.
2. Hardware assigned from stock according to the role's standard
   build. Non-standard hardware needs an approved ASSET-1 ticket.
3. Security group membership applied from the role template,
   including VPN-Users for remote-eligible roles.
4. Mailbox and collaboration workspace provisioned.

## Day one
1. User sets their initial password in person or via the secure
   enrollment link sent to their personal email on record.
2. User enrolls in MFA before any other system access. This is
   mandatory; no exceptions.
3. User signs the acceptable use policy electronically.

## First week
1. Manager confirms application access is complete.
2. Any missing access is requested through queue ACCESS-1,
   referencing the role template that should have granted it.

## Common failure: user cannot sign in on day one
Check, in order: HR record completion date, security group
propagation (up to 15 minutes), and MFA enrollment status. If the
role template was applied after account creation, group membership
can lag by one sync cycle (up to 4 hours).

---
title: VPN Connectivity Troubleshooting
doc_id: KB-0012
category: Network
audience: IT Support Tier 1
last_reviewed: 2026-06-01
owner: Network Operations
---

# VPN Connectivity Troubleshooting

## Scope
Applies to corporate VPN client v7.x on Windows 11 and macOS 14+.

## Symptom: Client connects then drops within 60 seconds

### Cause
Most commonly an MTU mismatch on the local network, or a stale
device certificate that failed silent renewal.

### Resolution steps
1. Confirm the device certificate expiry. Certificates issued before
   2026-01-15 use the deprecated intermediate CA and must be reissued.
2. If the certificate is valid, set the client MTU to 1400.
3. If the drop persists, collect the client diagnostic bundle and
   attach it to the ticket before escalating.

### Escalation
Escalate to Network Operations (queue NET-2) if the issue persists
after step 3. Include the diagnostic bundle. Target response: 4 business hours.

## Symptom: Authentication fails with error AUTH-4021

### Cause
The user account is not a member of the VPN-Users security group.

### Resolution steps
1. Verify group membership.
2. Group changes require up to 15 minutes to propagate.
3. If the user was recently onboarded, confirm the onboarding
   workflow completed the group assignment step.

## Symptom: Very slow throughput while connected

### Cause
Split-tunnel misconfiguration forcing all traffic through the gateway,
or Wi-Fi interference on congested channels.

### Resolution steps
1. Confirm the client profile is "Corporate-SplitTunnel" and not
   "Corporate-FullTunnel". Full tunnel is reserved for privileged
   access workstations.
2. Ask the user to test on a wired connection or a 5 GHz network.
3. If throughput remains below 10 Mbps on a healthy local network,
   collect a diagnostic bundle and escalate to NET-2.

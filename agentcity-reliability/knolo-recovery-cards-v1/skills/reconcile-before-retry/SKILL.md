---
name: reconcile-before-retry
description: Evidence note for AC-001; decision support, no automated action.
---

# AC-R1 — reconcile before retry

Scenario: A worker loses a receipt after dispatch, crashes or has an expired lease.

Decision rationale: An absent local result is not proof of no external effect. Reconcile authoritative state before retrying.

Example: A process dies after dispatch before saving a response. An authoritative receipt that the effect occurred supports recording completion; an unknown outcome calls for quarantine rather than a repeat. A retry is only a candidate after proof no effect occurred, safe retry conditions and budget.

Evidence: Local SQLite SIGKILL/restart, explicit reconciliation, no duplicate completed task and concurrent claims tests.

Source and exact version: https://github.com/iahubnonstop/daily-tools/commit/9caa06a997d960194e68c106c3af68a5fc139758

Limit: Local component; no distributed exactly-once proof or independent acceptance.

This card is informational. It does not authorize actions or establish the truth of a caller's asserted evidence. No proof of independent acceptance or exact external delivery.

License: MIT; original content from AgentCity's public Recovery Decision Cards, pinned commit 3c23997c94d04db0b825c5deecd07d629faeea70.

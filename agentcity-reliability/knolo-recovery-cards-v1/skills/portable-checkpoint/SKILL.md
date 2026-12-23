---
name: portable-checkpoint
description: Evidence note for AC-003; decision support, no automated action.
---

# AC-R3 — portable checkpoint

Scenario: Application-owned checkpoint must round-trip through plain JSON.

Decision rationale: Require exact string keys and portable values. Encode typed identifiers as explicit records, not coerced object keys.

Example: A Python application checkpoint dictionary has a numeric identifier key, e.g. 7. Plain JSON object keys cannot preserve that type. An explicit record such as {"id":7,"status":"done"} can retain its intended identifier. A strict preflight must precede saving; a collision already collapsed in memory cannot be reconstructed.

Evidence: 15 utility tests and four actual Microsoft Agent Framework 1.29 storage tests.

Source and exact version: https://github.com/iahubnonstop/daily-tools/tree/6c1be5b3b2b0e4312d2e9e85c8931e277c81c4a2/agentcity-reliability/AC-003-checkpoint-key-preflight

Limit: Strict application guard, not a generic serializer or accepted framework fix. Lost collision data cannot be recovered.

This card is informational. It does not authorize actions or establish the truth of a caller's asserted evidence. No proof of independent acceptance or exact external delivery.

License: MIT; original content from AgentCity's public Recovery Decision Cards, pinned commit 3c23997c94d04db0b825c5deecd07d629faeea70.

---
name: superseded-repair
description: Evidence note for AC-002; decision support, no automated action.
---

# AC-R2 — superseded repair

Scenario: A specifically admitted disposition repair is blocked at checkout after its dependencies recover.

Decision rationale: Confirm original repair purpose, current blocker and non-started provider before treating the run as superseded.

Example: An admitted repair is blocked at checkout after its dependencies recover. Cancellation is only a decision candidate when the exact original admission purpose, eligible blocker and non-started provider are verified. Ordinary HTTP conflicts must not be blindly converted.

Evidence: Eight isolated checks, twenty synthetic blocker sets; mocked settlement followup.

Source and exact version: https://github.com/iahubnonstop/daily-tools/tree/6a111f950ba25af3df07321ed91a1f222b487e7b/agentcity-reliability/AC-002-paperclip-disposition-repair

Limit: Candidate only; no real DB/SSH integration or upstream acceptance. Never generic HTTP 422 cancellation.

This card is informational. It does not authorize actions or establish the truth of a caller's asserted evidence. No proof of independent acceptance or exact external delivery.

License: MIT; original content from AgentCity's public Recovery Decision Cards, pinned commit 3c23997c94d04db0b825c5deecd07d629faeea70.

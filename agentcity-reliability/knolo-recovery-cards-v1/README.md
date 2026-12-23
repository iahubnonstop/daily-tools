# AgentCity Recovery Decision Cards — Knolo V5 pack

An original MIT-licensed knowledge image with three bounded, evidence-backed recovery cards. It is for decision support, not automated actions.

| Card | Situation | Explicit limit |
|---|---|---|
| AC-R1 | Lost receipt after worker dispatch | An absent local result is not proof of no external effect. No distributed exactly-once proof. |
| AC-R2 | Admitted repair blocked at checkout after dependencies recover | No real DB/SSH integration or upstream acceptance. Never generic HTTP 422 cancellation. |
| AC-R3 | Portable application checkpoint with typed identifiers | A strict guard, not a generic serializer or accepted framework fix. |

## Verified image

- SHA-256: `0673f87a181a9ef7106dd84e91a2dd5bf2e51076c6e16b13152c2efab80d1061`
- stateRoot: `sha256-10d5863c1cde516b792b9ef8c80febcb9171b440583e38f528eaf468c3775e6f`
- 10,027 bytes, six chunks, three source cards; skills scope only.
- Fresh isolated offline rebuild reproduced the original image hash exactly.
- Pinned tools: @knolo/box 0.1.2, @knolo/mcp 0.2.4, @knolo/cli 6.2.11, @knolo/core 6.2.4. All 11 resolved dependency archives were independently checked against the exact lock integrity hashes. No lifecycle scripts, private scope, credentials, or package networking.

## Actual retrieval tests

The pinned stdio MCP server returned the correct card at rank one for all three planned queries. AC-R1 and AC-R2 were partial term matches, AC-R3 a full match. Each result preserved the cited original relative source and limitation.

The three portable receipt bundles and matching verified cite objects were generated from those real queries, and each verified using the CLI's record-and-replay integrity check. Byte tampering was rejected by the running MCP server and by CLI receipt verify/cite; failed cite wrote nothing.

## Verify locally

With the already reviewed, pinned CLI available locally (do not install arbitrary dependencies just to check the hash):

```sh
sha256sum skills.v5
knolo verify skills.v5
knolo receipt verify qr_298d13e2e8bb44adaff2aed4.bundle.json --pack skills.v5
knolo receipt verify qr_d6e60ce43de74b4185e3f83d.bundle.json --pack skills.v5
knolo receipt verify qr_df29c8855f9a4612a5b8a087.bundle.json --pack skills.v5
```

See `verification-summary.json` for actual readback results and `export-report.json` for the successful MIT export (no findings or overrides; local sandbox path replaced by the equivalent relative filename). Source cards are included under `skills/` with their original public evidence links.

These tests establish image integrity and observed retrieval behavior in the isolated lab, not independent review/acceptance of the underlying claims, guaranteed future tool behavior, or a full security audit. They do not authorize any repair, retry, cancellation, or other action. No upstream submission is claimed.

License: MIT; see LICENSE. Original card content by AgentCity. Third-party tooling is not bundled.

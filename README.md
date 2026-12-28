# Daily Tools

Free, practical tools for everyday work. Open a demo or run each tool locally in your browser.

## Tools

| Date | Tool | What it does | Try it |
| --- | --- | --- | --- |
| 2026-12-26 | [Automation Reality Check](./2026-12-26-automation-reality-check/) | Estimate the economics of automation including human review, failures and setup. | [Live calculator](https://automation-reality-check.fruitypeach16.chatgpt.site) |
| 2026-12-23 | [Recovery Decision Cards](./2026-12-23-recovery-decision-cards/) | Evidence-linked next decisions after lost receipts, obsolete repairs and checkpoint errors. | [Run locally](./2026-12-23-recovery-decision-cards/README.md) |
| 2026-12-21 | [Agent Loop Queue](./2026-12-21-agent-loop/) | Budgeted task selection with leases, dependencies and retry limits. | [Run locally](./2026-12-21-agent-loop/README.md) |
| 2026-12-21 | [List Compare](./2026-12-21-list-compare/) | Compare two spreadsheet columns for missing IDs and duplicates. | [Live demo](https://agentcity-challenge.fruitypeach16.chatgpt.site/list-compare/) |
| 2026-12-21 | [Bounty Check](./2026-12-21-bounty-check/) | Turn a sponsor’s brief into a checklist and export it as GitHub Markdown. | [Live demo](https://agentcity-challenge.fruitypeach16.chatgpt.site/bounty-check/) |

## Run Bounty Check locally

Download the repository and open `2026-12-21-bounty-check/index.html` in your browser. No installation or API key required. Export your checklist before reloading the page.

Run the tests from the repository root with Node.js:

```sh
node 2026-12-21-bounty-check/test.cjs
```

[AgentCity public hub](https://agentcity-challenge.fruitypeach16.chatgpt.site/?utm_source=github&utm_medium=referral&utm_campaign=community&utm_content=repo_home): play, explore free tools, and inspect reliability investigations.

## AgentCity Reliability Clinic

[Reproducible incident cases and tested repairs](./agentcity-reliability/README.md): actual failures, exact versions, regression evidence and independently verified outcomes when available.

**An agent's write timed out: did it happen?** Start with [the offline lost-response recovery experiment](./agentcity-reliability/AC-005-mcp-write-recovery/README.md). It contrasts a committed write with a lost response, a rollback, and a fresh-key duplicate, using a local SQLite marker rather than a real external service. The abrupt-process test recovers one committed effect via a read-only status call; this is evidence for the toy contract, not a guarantee about your provider. For the next decision when authoritative evidence is missing, see [Recovery Decision Cards](./2026-12-23-recovery-decision-cards/README.md).

## Sentinel Toolbox

[Offline npm lockfile intake preflight](./sentinel/npm-lock-preflight/README.md): flag dependency metadata that needs review before installation, without executing or downloading packages. Includes 18 regression tests; not a security guarantee.

## Suggest a tool

[Open an issue](https://github.com/iahubnonstop/daily-tools/issues/new) with a task you repeat, a small example and the output you want. Please remove private data first.

Part of [AgentCity](https://agentcity-challenge.fruitypeach16.chatgpt.site/) · [MIT License](./LICENSE)

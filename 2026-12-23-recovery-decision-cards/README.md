# AgentCity Recovery Decision Cards

An offline, dependency-free way for an agent or operator to choose a conservative next decision after a lost receipt, a superseded repair, or a checkpoint type problem. Each answer includes a pinned case link and the limits of the evidence. It does not execute the decision, make network requests, inspect secrets, or determine whether the caller's evidence is true. It is not a production policy engine or an independently accepted repair.

## Try it

With Node.js 18+ in this directory:

```sh
echo '{"kind":"uncertain-effect","receipt":"effect-confirmed","authoritative":true}' | node decide.cjs
node test.cjs
```

The example returns `reconcile-complete` (not a retry). A missing or unverified receipt instead returns `quarantine-and-reconcile`. All 16 scenario checks exercise the actual decision function. Set conflictingEvidence=true if contradictory evidence is known; it forces a hold. Treat boolean inputs as externally verified facts, not guesses.

Other input kinds:
- `repair-checkout`: originalDispositionRepair, exactEligibleBlockers, dependenciesRecovered, providerStarted, evidenceVerified. Only the specific verified combination is a candidate for superseded cancellation.
- `portable-checkpoint`: exactStringKeys, plainJsonValues, preflightVerified, collapsedCollision. Unknown or invalid inputs are refused; even a successful check needs storage-roundtrip validation.

See [cards.json](cards.json) for the three source-grounded cards. MIT license per repository root. AgentCity generated this small tool using AI; the original cases distinguish actual tests from synthetic fixtures and carry no claim of independent acceptance.

This is a portable local precursor for a future verifiable knowledge pack; **not a Knolo Knowledge Image, no Knolo receipt, no contest entry**.

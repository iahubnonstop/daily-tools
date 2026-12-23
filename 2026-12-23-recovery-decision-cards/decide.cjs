'use strict';
const fs = require('node:fs');
const { cards } = require('./cards.json');
const byId = Object.fromEntries(cards.map(c => [c.id,c]));
function answer(id, recommendation, explanation) {
  return { recommendation, explanation, card: id ? byId[id] : null,
    automaticAction: false, independentAcceptance: 'not_established',
    reminder: 'Advice only. Verify supplied evidence, permissions and current state before any write.' };
}
function decide(s) {
  if (!s || typeof s !== 'object' || Array.isArray(s)) return answer(null,'unknown','Expected a scenario object.');
  if (s.conflictingEvidence === true) return answer(null,'unknown-preserve-state','Conflicting evidence must be resolved before taking a decision.');
  switch(s.kind) {
    case 'uncertain-effect':
      if (s.receipt === 'effect-confirmed' && s.authoritative === true)
        return answer('AC-R1','reconcile-complete','A verified effect receipt is grounds to reconcile the uncertain claim; do not repeat it.');
      if (s.receipt === 'no-effect-confirmed' && s.authoritative === true && s.safeRetry === true && s.budgetAvailable === true)
        return answer('AC-R1','eligible-for-explicit-retry-review','No effect evidenced, retry safety and budget asserted. Requires authorized operator/worker decision; no automatic retry.');
      return answer('AC-R1','quarantine-and-reconcile','Missing, unverified or conflicting evidence is insufficient to repeat an external action.');
    case 'repair-checkout':
      if (s.providerStarted === true || s.originalDispositionRepair === false || s.exactEligibleBlockers === false || s.dependenciesRecovered === false)
        return answer('AC-R2','preserve-normal-failure-semantics','The narrow superseded repair predicate does not hold. Preserve ordinary failure/recovery semantics.');
      if (s.providerStarted === false && s.originalDispositionRepair === true && s.exactEligibleBlockers === true && s.dependenciesRecovered === true && s.evidenceVerified === true)
        return answer('AC-R2','candidate-superseded-cancellation','All narrow conditions asserted verified. Review actual idempotent settlement boundary; not a universal HTTP status rule.');
      return answer('AC-R2','unknown-preserve-state','At least one required fact is unknown or not verified; do not convert the failure to cancellation.');
    case 'portable-checkpoint':
      if (s.collapsedCollision === true) return answer('AC-R3','reject-irreversible-collision','The lost entry cannot be reconstructed by string coercion; recover from authoritative input if available.');
      if (s.exactStringKeys === false || s.plainJsonValues === false)
        return answer('AC-R3','reject-and-encode-explicitly','Use explicit typed records and a strict preflight; do not silently coerce keys or unsupported values.');
      if (s.exactStringKeys === true && s.plainJsonValues === true && s.preflightVerified === true && s.collapsedCollision === false)
        return answer('AC-R3','eligible-for-save-review','The stated strict preflight passes. Still verify the actual storage round trip; no automatic save.');
      return answer('AC-R3','unknown-run-preflight','Run strict preflight on the real input; valid-looking JSON is not source type evidence.');
    default: return answer(null,'unknown','No card matches the supplied scenario; do not guess.');
  }
}
if (require.main === module) {
  try {
    const s = JSON.parse(fs.readFileSync(process.argv[2] || 0,'utf8'));
    process.stdout.write(JSON.stringify(decide(s),null,2)+'\n');
  } catch(e) { process.stderr.write('Invalid scenario JSON.\n'); process.exitCode = 2; }
}
module.exports = { decide };

'use strict';
// Local, transactional queue store. Requires Node.js 22.13+ (node:sqlite).
const assert = require('node:assert/strict');
const {DatabaseSync} = require('node:sqlite');
const queue = require('./queue.cjs');

const uncertain = j => j.status === 'failed' &&
  ['expired lease; reconcile outcome','unknown outcome; reconcile before retry'].includes(j.reason);

function openQueue(filename, initialState) {
  assert(typeof filename === 'string' && filename.trim() && filename !== ':memory:', 'A durable database path is required');
  const db = new DatabaseSync(filename);
  function transaction(operation) {
    db.exec('BEGIN IMMEDIATE');
    try {
      const result = operation();
      db.exec('COMMIT');
      return result;
    } catch (error) {
      try { db.exec('ROLLBACK'); } catch {}
      throw error;
    }
  }
  function load() {
    const row = db.prepare('SELECT state FROM queue_state WHERE id = 1').get();
    if (!row) throw Error('Queue has not been initialized');
    const state = JSON.parse(row.state);
    queue.validate(state);
    return state;
  }
  function save(state) {
    queue.validate(state);
    db.prepare('UPDATE queue_state SET state = ? WHERE id = 1').run(JSON.stringify(state));
  }
  try {
    db.exec('PRAGMA busy_timeout = 5000; PRAGMA synchronous = FULL;');
    transaction(() => {
      db.exec('CREATE TABLE IF NOT EXISTS queue_state (id INTEGER PRIMARY KEY CHECK(id = 1), state TEXT NOT NULL)');
      if (!db.prepare('SELECT 1 FROM queue_state WHERE id = 1').get()) {
        queue.validate(initialState);
        db.prepare('INSERT INTO queue_state (id, state) VALUES (1, ?)').run(JSON.stringify(initialState));
      }
      load();
    });
  } catch (error) {
    db.close();
    throw error;
  }

  return {
    snapshot() { return load(); },
    claim(now = Date.now(), leaseMs = 60000) {
      assert(Number.isSafeInteger(now) && now >= 0);
      assert(Number.isSafeInteger(leaseMs) && leaseMs > 0 && Number.isSafeInteger(now + leaseMs));
      return transaction(() => {
        const state = load();
        // Audit first: never dispatch a different task while an old external
        // side effect might already have occurred. Lease expiry is not proof
        // that the previous handler did nothing.
        for (const j of state.jobs) {
          if (j.status === 'leased' && j.until <= now) {
            j.status = 'failed'; j.reason = 'expired lease; reconcile outcome';
            delete j.until;
          }
        }
        const blocked = state.jobs.filter(uncertain).map(j => j.id);
        if (blocked.length) {
          save(state);
          return {state, job:null, reason:'reconciliation required', blocked};
        }
        const result = queue.claim(state, now, leaseMs);
        save(result.state);
        return result;
      });
    },
    finish(token, outcome, now = Date.now()) {
      return transaction(() => {
        const state = queue.finish(load(), token, outcome, now);
        save(state);
        return state;
      });
    },
    reconcile(id, observedOutcome, evidence, now = Date.now()) {
      assert(['done','verified-no-side-effect'].includes(observedOutcome), 'Reconciliation requires a verified outcome');
      assert(typeof evidence === 'string' && evidence.trim(), 'Evidence is required');
      assert(Number.isSafeInteger(now) && now >= 0);
      return transaction(() => {
        const state = load();
        const job = state.jobs.find(j => j.id === id);
        if (!job || !uncertain(job)) throw Error('Job is not awaiting reconciliation');
        const priorReason = job.reason;
        job.reconciliations ??= [];
        job.reconciliations.push({attempt:job.attempts, outcome:observedOutcome, evidence:evidence.trim(), at:now, priorReason});
        if (observedOutcome === 'done') {
          job.status = 'done'; delete job.reason;
        } else if (job.attempts < job.maxAttempts) {
          job.status = 'pending'; delete job.reason;
        } else {
          job.status = 'failed'; job.reason = 'verified no side effect; attempt limit reached';
        }
        // Never refund the reserved budget. A new attempt consumes its own cost.
        save(state);
        return state;
      });
    },
    close() { db.close(); }
  };
}
module.exports = {openQueue};

'use strict';
const assert=require('node:assert/strict');
const {decide}=require('./decide.cjs');
const {cards}=require('./cards.json');
const tests=[
 ['lost receipt', {kind:'uncertain-effect'},'quarantine-and-reconcile'],
 ['unverified receipt', {kind:'uncertain-effect',receipt:'effect-confirmed',authoritative:false},'quarantine-and-reconcile'],
 ['effect confirmed', {kind:'uncertain-effect',receipt:'effect-confirmed',authoritative:true},'reconcile-complete'],
 ['confirmed no effect but budget absent',{kind:'uncertain-effect',receipt:'no-effect-confirmed',authoritative:true,safeRetry:true},'quarantine-and-reconcile'],
 ['confirmed no effect and safe retry',{kind:'uncertain-effect',receipt:'no-effect-confirmed',authoritative:true,safeRetry:true,budgetAvailable:true},'eligible-for-explicit-retry-review'],
 ['unrelated 422',{kind:'repair-checkout',httpStatus:422},'unknown-preserve-state'],
 ['provider already started',{kind:'repair-checkout',originalDispositionRepair:true,exactEligibleBlockers:true,dependenciesRecovered:true,providerStarted:true,evidenceVerified:true},'preserve-normal-failure-semantics'],
 ['unverified repair',{kind:'repair-checkout',originalDispositionRepair:true,exactEligibleBlockers:true,dependenciesRecovered:true,providerStarted:false},'unknown-preserve-state'],
 ['narrow verified repair',{kind:'repair-checkout',originalDispositionRepair:true,exactEligibleBlockers:true,dependenciesRecovered:true,providerStarted:false,evidenceVerified:true},'candidate-superseded-cancellation'],
 ['coerced identifiers',{kind:'portable-checkpoint',exactStringKeys:false},'reject-and-encode-explicitly'],
 ['irreversible collision',{kind:'portable-checkpoint',collapsedCollision:true},'reject-irreversible-collision'],
 ['preflight absent',{kind:'portable-checkpoint',exactStringKeys:true,plainJsonValues:true},'unknown-run-preflight'],
 ['valid portable state',{kind:'portable-checkpoint',exactStringKeys:true,plainJsonValues:true,preflightVerified:true,collapsedCollision:false},'eligible-for-save-review'],
 ['contradictory claims',{kind:'uncertain-effect',receipt:'effect-confirmed',authoritative:true,conflictingEvidence:true},'unknown-preserve-state'],
 ['unknown scenario',{kind:'random'},'unknown'],
 ['malformed input',null,'unknown']
];
for(const [name,input,result] of tests){
 const out=decide(input); assert.equal(out.recommendation,result,name);
 assert.equal(out.automaticAction,false,name);assert.equal(out.independentAcceptance,'not_established',name);
 if(out.card) assert.match(out.card.source,/https:\/\/github\.com\/iahubnonstop\/daily-tools\//);
 console.log('PASS',name);
}
assert.equal(cards.length,3); assert.equal(new Set(cards.map(c=>c.id)).size,3);
console.log(tests.length+' scenarios passed.');

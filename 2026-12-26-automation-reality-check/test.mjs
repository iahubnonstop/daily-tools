import assert from 'node:assert/strict';import {calculate,defaults,breakEvenAt} from './dist/calc.mjs';
const a=calculate(defaults);
assert.equal(a.humanMin,8);assert.equal(a.savedHours,20);assert.equal(a.cashCost,45);assert.equal(a.netMonthly,555);assert.equal(a.investment,240);assert.equal(a.yearOne,6420);assert.equal(a.runThreshold,4);assert.equal(a.monthsToBreakEven,240/555);
assert.equal(calculate({...defaults,runs:0}).netMonthly,-20);assert.equal(calculate({...defaults,hourValue:0}).monthsToBreakEven,null);assert.equal(calculate({...defaults,failPct:100,reviewMin:20}).savedHours,-100/3);assert.equal(calculate({...defaults,setupCash:100}).investment,340);
for(const failPct of [-1,101,NaN,Infinity,'10'])assert.throws(()=>calculate({...defaults,failPct}));assert.throws(()=>calculate({}));assert.equal(breakEvenAt(defaults,4).netMonthly,3);
assert.equal(calculate({...defaults,manualMin:8}).runThreshold,null);
console.log('PASS: formula, expected failures, negative/zero results, boundary validation, break-even and setup.');

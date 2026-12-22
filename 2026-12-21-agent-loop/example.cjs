'use strict';
const {openQueue}=require('./durable.cjs');
const state={limit:3,spent:0,jobs:[
 {id:'check',priority:10,cost:1,after:[],status:'pending',attempts:0,maxAttempts:2},
 {id:'report',priority:5,cost:1,after:['check'],status:'pending',attempts:0,maxAttempts:1}
]};
const db = openQueue(process.argv[2] || './agent-loop-demo.sqlite',state);
const handlers={check:()=>console.log('Example check'),report:()=>console.log('Example report')};
try {
 while(true){
  const next=db.claim(Date.now());
  if(!next.job){console.log(next.reason,'| units spent:',next.state.spent);break;}
  let outcome;
  try { handlers[next.job.id](); outcome='done'; }
  catch { outcome='unknown'; }
  db.finish(next.job,outcome,Date.now());
  if(outcome==='unknown')break;
 }
} finally { db.close(); }

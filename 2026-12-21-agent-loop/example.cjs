const {claim,finish}=require('./queue.cjs');
let state={limit:3,spent:0,jobs:[
 {id:'check',priority:10,cost:1,after:[],status:'pending',attempts:0,maxAttempts:2},
 {id:'report',priority:5,cost:1,after:['check'],status:'pending',attempts:0,maxAttempts:1}
]};
const handlers={check:()=>console.log('Example check'),report:()=>console.log('Example report')};
while(true){
 const next=claim(state,Date.now());
 state=next.state;
 if(!next.job){console.log(next.reason,'| units spent:',state.spent);break;}
 try{handlers[next.job.id]();state=finish(state,next.job,'done',Date.now());}
 catch{state=finish(state,next.job,'unknown',Date.now());break;}
}

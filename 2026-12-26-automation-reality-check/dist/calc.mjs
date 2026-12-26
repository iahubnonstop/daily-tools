export const version="1.0.0";
export const defaults={manualMin:20,reviewMin:5,failPct:15,reworkMin:20,runs:100,hourValue:30,runCost:0.25,monthlyCost:20,setupHours:8,setupCash:0};
const limits={manualMin:1440,reviewMin:1440,failPct:100,reworkMin:1440,runs:1000000,hourValue:10000,runCost:100000,monthlyCost:10000000,setupHours:100000,setupCash:10000000};
export function calculate(raw){
 const x={};for(const k of Object.keys(defaults)){if(typeof raw[k]!=="number"||!Number.isFinite(raw[k])||raw[k]<0||raw[k]>limits[k])throw Error("Invalid "+k);x[k]=raw[k];}
 const humanMin=x.reviewMin+x.failPct/100*x.reworkMin;
 const savedHours=(x.manualMin-humanMin)*x.runs/60;
 const cashCost=x.runCost*x.runs+x.monthlyCost;
 const laborValue=savedHours*x.hourValue, netMonthly=laborValue-cashCost;
 const investment=x.setupHours*x.hourValue+x.setupCash;
 const marginalValue=(x.manualMin-humanMin)*x.hourValue/60-x.runCost;
 const monthsToBreakEven=netMonthly>0?investment/netMonthly:null;
 const runThreshold=marginalValue>0?Math.ceil(x.monthlyCost/marginalValue):null;
 return {humanMin,savedHours,cashCost,laborValue,netMonthly,investment,marginalValue,monthsToBreakEven,runThreshold,yearOne:12*netMonthly-investment,manualHours:x.manualMin*x.runs/60,automatedHours:humanMin*x.runs/60};
}
export function breakEvenAt(x,monthlyRuns){return calculate({...x,runs:monthlyRuns});}

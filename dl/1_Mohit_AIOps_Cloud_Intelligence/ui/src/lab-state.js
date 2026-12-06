export const KEYS=['cpu','memory','latency','sockets'];
export const onlyTelemetry=point=>Object.fromEntries(KEYS.map(k=>[k,point[k]]));
export const DEFAULT_POLICY={open_after_consecutive_high:2,close_after_consecutive_low:3,high_ratio:1,low_ratio:.8};
export const initialAlert=()=>({active:false,highCount:0,lowCount:0,events:[],openedAt:null});

export function advanceAlert(previous,ratio,sample,timestamp,policy=DEFAULT_POLICY){
  const next={...previous,events:[...previous.events]};
  if(!Number.isFinite(ratio))return next;
  next.highCount=ratio>policy.high_ratio?previous.highCount+1:0;
  next.lowCount=ratio<policy.low_ratio?previous.lowCount+1:0;
  if(!previous.active&&next.highCount>=policy.open_after_consecutive_high){
    next.active=true;next.openedAt=sample;
    next.events.push({type:'ALERT_OPENED',sample,timestamp,ratio});
  }else if(previous.active&&next.lowCount>=policy.close_after_consecutive_low){
    next.active=false;next.events.push({type:'ALERT_CLEARED',sample,timestamp,ratio,
      samples_since_open:sample-previous.openedAt});next.openedAt=null;
  }
  return next;
}
export function injectPoint(point,mode){
  const out={...point,injected_fault:mode};
  if(mode==='cpu_spike')out.cpu=Math.min(100,out.cpu+30);
  else if(mode==='memory_pressure')out.memory=Math.min(100,out.memory+25);
  else if(mode==='network_pressure'){out.latency+=200;out.sockets+=500;}
  return out;
}
export function editWindow(window,feature,delta){
  return window.map((point,i)=>{
    const next={...point};
    if(i>=6)next[feature]=Math.max(0,Math.min(feature==='cpu'||feature==='memory'?100:feature==='latency'?60000:1000000,next[feature]+delta));
    return next;
  });
}

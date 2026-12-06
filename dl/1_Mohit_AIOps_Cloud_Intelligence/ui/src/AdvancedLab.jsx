import React,{useEffect,useRef,useState} from 'react';
import {Panel,Plot} from './components.jsx';
import {request} from './api.js';
import {KEYS,onlyTelemetry,initialAlert,advanceAlert,injectPoint,editWindow} from './lab-state.js';

const labels=['CPU (%)','Memory (%)','Latency (ms)','Sockets'];
const units=['%','%','ms','connections'];
const n=value=>Number(value).toPrecision(4);
function download(value,name){
  const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));
  const anchor=document.createElement('a');anchor.href=url;anchor.download=name;anchor.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export default function AdvancedLab({available=false}){
  const [lab,setLab]=useState(null),[dataset,setDataset]=useState('controlled_dynamics'),[loading,setLoading]=useState(false),[error,setError]=useState('');
  const [history,setHistory]=useState([]),[frames,setFrames]=useState([]),[result,setResult]=useState(null),[alert,setAlert]=useState(initialAlert);
  const [running,setRunning]=useState(false),[replayBusy,setReplayBusy]=useState(false),[mode,setMode]=useState('none');
  const [feature,setFeature]=useState('memory'),[delta,setDelta]=useState(0),[whatIf,setWhatIf]=useState(null),[whatBusy,setWhatBusy]=useState(false);
  const [plotFeature,setPlotFeature]=useState(1);
  const cursor=useRef(12),historyRef=useRef([]),alertRef=useRef(initialAlert()),modeRef=useRef('none'),busyRef=useRef(false),generation=useRef(0);

  function commit(bootstrap){
    setLab(bootstrap);const initial=bootstrap.points.slice(0,12);historyRef.current=initial;cursor.current=12;
    setHistory(initial);setFrames([]);setResult(null);const clear=initialAlert();alertRef.current=clear;setAlert(clear);
    setWhatIf(null);setDelta(0);setMode('none');modeRef.current='none';setError('');
  }
  async function load(){
    const id=++generation.current;setLoading(true);setError('');setResult(null);setFrames([]);setHistory([]);setAlert(initialAlert());setWhatIf(null);
    try{const data=await request(`/api/lab/bootstrap?dataset=${dataset}&seed=7`);if(id===generation.current)commit(data)}
    catch(e){if(id===generation.current)setError(e.message)}finally{if(id===generation.current)setLoading(false)}
  }
  useEffect(()=>{if(available)load();else setRunning(false);return()=>{generation.current++}},[available,dataset]);

  async function advance(signal){
    if(busyRef.current||!lab||cursor.current>=lab.points.length)return false;
    busyRef.current=true;setReplayBusy(true);
    try{
      const point=injectPoint(lab.points[cursor.current],modeRef.current);
      const next=[...historyRef.current,point].slice(-96);
      const response=await request('/api/lab/analyze',{method:'POST',headers:{'Content-Type':'application/json'},signal,
        body:JSON.stringify({dataset:lab.dataset,seed:7,window:next.slice(-12).map(onlyTelemetry),recent:next.map(onlyTelemetry)})});
      if(signal?.aborted)return false;
      cursor.current++;historyRef.current=next;setHistory(next);setResult(response);setWhatIf(null);
      const sample=cursor.current;
      const updated=advanceAlert(alertRef.current,response.threshold_ratio,sample,point.timestamp,lab.alert_policy);
      alertRef.current=updated;setAlert(updated);
      setFrames(previous=>[...previous,{sample,timestamp:point.timestamp,ratio:response.threshold_ratio,
        injected_fault:point.injected_fault,verdict:response.is_anomaly,drift:response.drift.status}]);
      return cursor.current<lab.points.length;
    }finally{busyRef.current=false;setReplayBusy(false)}
  }
  useEffect(()=>{
    if(!running||!lab)return;
    let timer,stopped=false;const controller=new AbortController();
    async function tick(){
      try{const more=await advance(controller.signal);if(stopped)return;if(more)timer=setTimeout(tick,700);else setRunning(false)}
      catch(e){if(!stopped){setError(e.message);setRunning(false)}}
    }
    tick();
    return()=>{stopped=true;clearTimeout(timer);controller.abort()};
  },[running,lab]);
  async function step(){try{await advance()}catch(e){setError(e.message)}}
  async function compare(){
    setWhatBusy(true);setError('');setWhatIf(null);
    const original=historyRef.current.slice(-12).map(onlyTelemetry),edited=editWindow(original,feature,delta);
    try{
      const payload={dataset:lab.dataset,seed:7,recent:historyRef.current.map(onlyTelemetry)};
      const before=await request('/api/lab/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...payload,window:original})});
      const after=await request('/api/lab/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...payload,window:edited,explain:true})});
      setWhatIf({before,after,feature,delta,edited,original});
    }catch(e){setError(e.message)}finally{setWhatBusy(false)}
  }
  if(!available)return <Panel title="Advanced demo lab"><p>Restart the backend once using Restart_Demo.command, then refresh to enable replay, what-if inference and drift monitoring.</p></Panel>;
  const busy=loading||running||replayBusy||whatBusy;
  return <div className="stack">
    <div className="intro"><h1>Watch, intervene, and investigate.</h1><p>Replay held-out telemetry through the GRU, inject a controlled fault, and inspect changing scores and data distributions. Every analyzed window runs real backend inference.</p></div>
    {error&&<p role="alert" className="error">{error}</p>}
    <Panel title="Replay control" aside={lab&&<span className={`badge ${alert.active?'badge-err':'badge-ok'}`}>{alert.active?'ALERT ACTIVE':'NO ACTIVE ALERT'}</span>}>
      <div className="research-controls"><div><label htmlFor="lab-dataset">Source data</label><select id="lab-dataset" disabled={busy} value={dataset} onChange={e=>{setLab(null);setDataset(e.target.value)}}><option value="controlled_dynamics">Generated dynamics (synthetic)</option><option value="csv_reference">Original educational CSV (unlabelled)</option></select></div><div><label htmlFor="lab-fault">Inject into subsequent replayed readings</label><select id="lab-fault" disabled={loading||whatBusy||!lab} value={mode} onChange={e=>{setMode(e.target.value);modeRef.current=e.target.value}}><option value="none">No added fault</option><option value="cpu_spike">CPU +30 percentage points</option><option value="memory_pressure">Memory +25 percentage points</option><option value="network_pressure">Latency +200 ms / sockets +500</option></select></div></div>
      <div className="lab-actions"><button className="primary-btn" disabled={!lab||loading||whatBusy||(!running&&replayBusy)||cursor.current>=(lab?.points.length||0)} onClick={()=>setRunning(v=>!v)}>{running?'Pause replay':loading?'Loading source…':'Play replay'}</button><button className="secondary-btn" disabled={busy||!lab||cursor.current>=lab.points.length} onClick={step}>Step one reading</button><button className="secondary-btn" disabled={busy||!lab} onClick={()=>commit(lab)}>Reset replay</button>{!lab&&!loading&&<button className="secondary-btn" onClick={load}>Retry source</button>}</div>
      {lab&&<p className="note">{lab.source} · reading {cursor.current} / {lab.points.length} · 5 minutes per original reading, replayed at an accelerated pace. This is not live cloud traffic. Faults edit input values and never modify your computer.</p>}
      <p className="note">Alert opens after two consecutive windows above ratio 1. It clears after three consecutive windows below 0.8. This illustrative hysteresis reduces single-window alert changes; it is not a calibrated incident policy. Removing an injection affects future readings; older injected readings remain in the 12-point window.</p>
    </Panel>
    {frames.length>0&&<Panel title="Moving anomaly score"><Plot title="GRU window error / calibration threshold" labels={frames.map(f=>f.sample)} series={[{label:'Error ratio',values:frames.map(f=>f.ratio),color:'#2563eb'},{label:'Single-window threshold',values:frames.map(()=>1),color:'#a16207',dashed:true}]}/><p className="note">Each point is a new 12-reading window analyzed on the backend. A ratio is not an anomaly probability. Alert state also uses consecutive-window rules.</p></Panel>}
    {lab&&<Panel title="Telemetry in the replay buffer"><label htmlFor="lab-plot-feature">Plot feature</label><select id="lab-plot-feature" value={plotFeature} onChange={e=>setPlotFeature(Number(e.target.value))}>{labels.map((label,i)=><option key={label} value={i}>{label}</option>)}</select><Plot title={labels[plotFeature]} unit={units[plotFeature]} labels={history.map((_,i)=>cursor.current-history.length+i+1)} series={[{label:'Replayed values (including selected injections)',values:history.map(p=>p[KEYS[plotFeature]]),color:'#2563eb'}]}/></Panel>}
    {lab&&<Panel title="What-if neural analysis"><p>Pause the replay, adjust one feature in the final six readings, and rerun both the original and edited window. These edits affect only the comparison; they do not change the replay buffer.</p><div className="research-controls"><div><label htmlFor="what-feature">Feature to edit</label><select id="what-feature" value={feature} disabled={busy} onChange={e=>{setFeature(e.target.value);setDelta(0);setWhatIf(null)}}>{KEYS.map((k,i)=><option key={k} value={k}>{labels[i]}</option>)}</select></div><div><label htmlFor="what-delta">Add to final six readings ({units[KEYS.indexOf(feature)]})</label><input id="what-delta" type="number" disabled={busy} value={delta} min={-1000000} max={1000000} step="1" onChange={e=>{setDelta(Number(e.target.value));setWhatIf(null)}}/></div></div><button className="primary-btn" disabled={busy||!Number.isFinite(delta)} onClick={compare}>{whatBusy?'Computing both windows and gradients…':'Compare original and edited inputs'}</button><p className="note">Values are bounded to valid physical/API limits. This tests model sensitivity; reducing the score does not establish a repaired or healthy system.</p>
      {whatIf&&<><table><thead><tr><th>Window</th><th>Prediction MSE</th><th>Error / threshold</th><th>Verdict</th></tr></thead><tbody>{[['Original',whatIf.before],['Edited',whatIf.after]].map(([name,r])=><tr key={name}><th>{name}</th><td>{n(r.prediction_mse)}</td><td>{r.threshold_ratio.toFixed(2)}×</td><td>{r.is_anomaly?'Anomaly':'Within baseline'}</td></tr>)}</tbody></table><Plot title="Edited telemetry and its GRU next-step forecast" unit={units[KEYS.indexOf(whatIf.feature)]} labels={Array.from({length:11},(_,i)=>i+2)} onset={5} series={[{label:'Original reading',values:whatIf.original.slice(1).map(p=>p[whatIf.feature]),color:'#52525b'},{label:'Edited reading',values:whatIf.edited.slice(1).map(p=>p[whatIf.feature]),color:'#2563eb'},{label:'Forecast for edited sequence',values:whatIf.after.next_step_predictions.map(row=>row[KEYS.indexOf(whatIf.feature)]),color:'#a16207',dashed:true}]}/><p className="note">Edited feature: {whatIf.feature}; requested adjustment: {whatIf.delta}. Clipping may reduce the applied change.</p><table><thead><tr><th>Feature</th><th>Share of local gradient sensitivity</th></tr></thead><tbody>{Object.entries(whatIf.after.sensitivity.feature_share).map(([key,value])=><tr key={key}><th>{key}</th><td>{(value*100).toFixed(1)}%</td></tr>)}</tbody></table><p className="note">{whatIf.after.sensitivity.note}</p></>}
    </Panel>}
    <Panel title="Distribution drift monitor">
      {result?<><p role="status">{result.drift.status.replaceAll('_',' ')} · {result.drift.current_rows} recent readings / {result.drift.reference_rows} training reference rows.</p>{Object.keys(result.drift.features).length>0&&<div className="table-scroll"><table><thead><tr><th>Feature</th><th>PSI</th><th>Mean shift (training SD)</th><th>Shift flag</th></tr></thead><tbody>{Object.entries(result.drift.features).map(([key,value])=><tr key={key}><th>{key}</th><td>{n(value.psi)}</td><td>{value.standardized_mean_shift.toFixed(2)}</td><td>{value.shift_flag?'Flagged':'No flag'}</td></tr>)}</tbody></table></div>}<p className="note">At least 30 recent readings are required. PSI compares training-quantile histograms with half-count smoothing; 0.2 is an illustrative warning cutoff. No retraining or threshold adaptation occurs. Drift uses the replay history; isolated what-if edits do not update that history.</p><p className="note">{result.drift.note}</p></>:<p>Run or step the replay. Drift analysis begins after 30 readings; the model can score a 12-reading window earlier.</p>}
    </Panel>
    <Panel title="Incident timeline and evidence export"><div className="table-scroll"><table><thead><tr><th>Event</th><th>Replay reading</th><th>Source timestamp</th><th>Error ratio</th></tr></thead><tbody>{alert.events.length?alert.events.map((event,i)=><tr key={i}><th>{event.type.replaceAll('_',' ')}</th><td>{event.sample}</td><td>{event.timestamp}</td><td>{event.ratio.toFixed(2)}×</td></tr>):<tr><td colSpan="4">No alert transitions yet. These events follow the displayed illustrative policy.</td></tr>}</tbody></table></div><button className="secondary-btn" disabled={busy||!lab||!frames.length} onClick={()=>download({schema_version:1,exported_at:new Date().toISOString(),source:lab.source,dataset:lab.dataset,seed:7,sample_interval_seconds:300,model:'GRU next-step predictor',alert_policy:lab.alert_policy,frames,events:alert.events,recent_input:history,last_analysis:result,what_if:whatIf,execution_performed:false,limitations:['Accelerated held-out replay, not live production traffic.','Injected faults only edit input data.','Alert and drift policies are illustrative; no recovery is executed or verified.']},'telemetry-investigation.json')}>Download investigation evidence</button><p className="note">The export contains source metadata, injections, model scores, event transitions, drift diagnostics and any what-if comparison. Alert clearance is a model-policy event, not measured service recovery.</p></Panel>
  </div>;
}

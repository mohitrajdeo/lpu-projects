import React, { useEffect, useId, useState } from 'react';
const num=n=>Number(n).toPrecision(4);

const ICON_PATHS = {
  showcase: <><rect x="3" y="4" width="18" height="13" rx="2"/><path d="m10 8 5 3-5 3zM12 17v4m-4 0h8"/></>,
  model: <path d="M3 12h4l3-7 4 14 3-7h4"/>,
  experiment: <><path d="M9 3h6M10 3v6l-6 10a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2L14 9V3M7 15h10"/></>,
  research: <><path d="M4 4h6a3 3 0 0 1 2 1 3 3 0 0 1 2-1h6v15h-6a3 3 0 0 0-2 1 3 3 0 0 0-2-1H4zM12 5v15"/></>,
  arena: <><path d="M4 20V10h4v10M10 20V4h4v16M16 20V7h4v13"/></>,
  lab: <><rect x="4" y="4" width="16" height="16" rx="3"/><path d="m10 8 6 4-6 4z"/></>,
  operations: <><path d="m4 6 5 6-5 6M12 18h8"/></>,
};
export function Icon({name}) {
  return <svg className="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{ICON_PATHS[name]||ICON_PATHS.model}</svg>;
}
export function Panel({title,children,aside}) {
  return <section className="panel"><div className="panel-header"><h2>{title}</h2>{aside}</div><div className="panel-body">{children}</div></section>;
}

const FLOW = [
  ['Telemetry', '4 × 12 input', 'Twelve consecutive readings of CPU, memory, latency, and active sockets enter the model.'],
  ['Encoder', 'Conv1d + pooling', 'Convolution layers learn local patterns; temporal pooling compresses the sequence.'],
  ['Decoder', 'Reconstruction', 'The decoder reconstructs the telemetry from the compressed representation.'],
  ['Compare', 'MSE / threshold', 'Reconstruction error is compared with the validation threshold. A ratio above 1 triggers an alert.'],
];
export function ModelFlow() {
  const [step,setStep]=useState(0),[playing,setPlaying]=useState(false);
  useEffect(()=>{
    if(!playing)return;
    const timer=setTimeout(()=>{if(step===FLOW.length-1)setPlaying(false);else setStep(step+1)},900);
    return()=>clearTimeout(timer);
  },[playing,step]);
  function play(){
    if(playing){setPlaying(false);return;}
    if(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches){setStep(3);return;}
    setStep(0);setPlaying(true);
  }
  return <section className={`model-flow ${playing?'flow-playing':''}`} aria-label="Autoencoder walkthrough">
    <div className="flow-heading"><h2>Inside the autoencoder</h2><button className="flow-play" onClick={play}>{playing?'Pause walkthrough':'Play walkthrough'}<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">{playing?<path d="M4 3h3v10H4zm5 0h3v10H9z"/>:<path d="m5 3 8 5-8 5z"/>}</svg></button></div>
    <div className="flow-track">{FLOW.map(([label,detail],i)=><button className={`flow-node ${step===i?'current':''} ${step>i?'complete':''}`} key={label} aria-pressed={step===i} onClick={()=>{setPlaying(false);setStep(i)}}><span className="node-symbol" aria-hidden="true">{i===0?<svg viewBox="0 0 32 32"><path d="M5 24V14m7 10V7m8 17V11m7 13V4"/></svg>:i===1||i===2?<svg viewBox="0 0 32 32"><path d={i===1?'M5 5h8m-8 11h8M5 27h8m6-16h8m-8 10h8M13 5l6 6m-6 5 6-5m-6 5 6 5m-6 6 6-6':'M5 11h8M5 21h8m6-16h8m-8 11h8m-8 11h8M13 11l6-6m-6 6 6 5m-6 5 6-5m-6 5 6 6'}/></svg>:<svg viewBox="0 0 32 32"><path d="M4 23h24M7 18l6-7 6 5 7-10M5 13h22"/></svg>}</span><strong>{label}</strong><small>{detail}</small></button>)}</div>
    <p className="flow-description" role="status">{FLOW[step][2]}</p><p className="flow-caption">Interactive architecture guide · use the steps or play</p>
  </section>;
}
export function LoadingResult(){
  return <div className="loading-result" role="status"><p>Loading the held-out sample and computing its reconstruction.</p><div className="skeleton-row" aria-hidden="true"><span/><span/><span/></div><div className="skeleton-chart" aria-hidden="true"/><span className="note">Running the neural network…</span></div>;
}
export function Plot({series,labels,title,unit='',onset=null,regions=[],xLabel='Sample / epoch'}) {
  const [active,setActive]=useState(null),hintId=useId();
  const values=series.flatMap(s=>s.values);
  if (!values.length) return null;
  let lo=Math.min(...values), hi=Math.max(...values);
  const pad=Math.max((hi-lo)*.12,.000001);lo=lo>=0?Math.max(0,lo-pad):lo-pad;hi+=pad;
  const width=720,height=260,left=70,right=20,top=20,bottom=40;
  const xx=i=>left+i*(width-left-right)/Math.max(1,labels.length-1);
  const yy=v=>height-bottom-(v-lo)*(height-top-bottom)/(hi-lo);
  const index=active===null?null:Math.max(0,Math.min(labels.length-1,active));
  function inspect(e){
    const bounds=e.currentTarget.getBoundingClientRect();
    const x=(e.clientX-bounds.left)/bounds.width*width;
    setActive(Math.max(0,Math.min(labels.length-1,Math.round((x-left)/(width-left-right)*(labels.length-1)))));
  }
  function navigate(e){
    if(!['ArrowLeft','ArrowRight','Home','End','Escape'].includes(e.key))return;
    e.preventDefault();
    if(e.key==='Escape')setActive(null);
    else if(e.key==='Home')setActive(0);
    else if(e.key==='End')setActive(labels.length-1);
    else setActive(Math.max(0,Math.min(labels.length-1,(index??0)+(e.key==='ArrowRight'?1:-1))));
  }
  return <figure className="plot"><figcaption>{title}{unit ? ` (${unit})` : ''}</figcaption>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={title} aria-describedby={hintId} tabIndex="0" onPointerMove={inspect} onPointerLeave={()=>setActive(null)} onFocus={()=>setActive(0)} onBlur={()=>setActive(null)} onKeyDown={navigate}>
      {[0,.25,.5,.75,1].map(t=>{const v=lo+t*(hi-lo);return <g key={t}><line className="plot-grid" x1={left} x2={width-right} y1={yy(v)} y2={yy(v)}/><text x={left-8} y={yy(v)+4} textAnchor="end">{v>=1?v.toFixed(1):v.toPrecision(2)}</text></g>})}
      {labels.map((v,i)=>(i===0||i===labels.length-1||i%Math.max(1,Math.floor(labels.length/6))===0)&&<text key={i} x={xx(i)} y={height-15} textAnchor="middle">{v}</text>)}
      {regions.map((region,i)=><g key={`region-${i}`}><rect x={xx(region.start)} y={top} width={Math.max(0,xx(region.end)-xx(region.start))} height={height-top-bottom} fill="#fef3c7" opacity=".5"/><title>{region.label||'Published anomaly window'}</title></g>)}
      {onset!==null&&<g><rect x={xx(onset)} y={top} width={Math.max(0,width-right-xx(onset))} height={height-top-bottom} fill="#fef3c7" opacity=".35"/><line x1={xx(onset)} x2={xx(onset)} y1={top} y2={height-bottom} stroke="#a16207" strokeDasharray="4 4"/><text x={xx(onset)+6} y={top+12}>Fault onset</text></g>}
      <g className="plot-traces" key={series.map(s=>s.label).join('-')}>{series.map(s=><polyline key={s.label} fill="none" stroke={s.color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" strokeDasharray={s.dashed?'6 4':undefined} points={s.values.map((v,i)=>`${xx(i)},${yy(v)}`).join(' ')}/>)}</g>
      {index!==null&&<g className="plot-cursor"><line x1={xx(index)} x2={xx(index)} y1={top} y2={height-bottom} stroke="#94a3b8" strokeDasharray="3 3"/>{series.map(s=>Number.isFinite(s.values[index])&&<circle key={s.label} cx={xx(index)} cy={yy(s.values[index])} r="4" fill="white" stroke={s.color} strokeWidth="2"/>)}</g>}
    </svg>
    <div className="chart-inspector" id={hintId}>{index===null?<span>Inspect a reading: hover, tap, or focus the chart and use the arrow keys.</span>:<><strong>{xLabel} {labels[index]}</strong>{series.map(s=><span key={s.label}><i style={{background:s.color}}/>{s.label}: <b>{num(s.values[index])}{unit?` ${unit}`:''}</b></span>)}</>}</div>
    <div className="plot-legend">{series.map(s=><span key={s.label}><i style={{background:s.color}}/>{s.label}{s.dashed?' (dashed)':''}</span>)}</div>
    <details><summary>View chart values</summary><div className="table-scroll"><table><thead><tr><th>{xLabel}</th>{series.map(s=><th key={s.label}>{s.label}</th>)}</tr></thead><tbody>{labels.map((v,i)=><tr key={i}><td>{v}</td>{series.map(s=><td key={s.label}>{num(s.values[i])}</td>)}</tr>)}</tbody></table></div></details>
  </figure>;
}

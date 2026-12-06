// Runtime control checks in a small DOM harness. This is not a visual browser test.
const test=require('node:test');const assert=require('node:assert/strict');
const fs=require('node:fs');const path=require('node:path');const vm=require('node:vm');
const root=path.join(__dirname,'..');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const payload=JSON.parse(html.match(/<script id="deck-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
class Element{
 constructor(classes=''){this.classes=new Set(classes.split(' ').filter(Boolean));this.handlers={};this.attributes={};this.style={};this.dataset={};this.value='';this.hidden=false;this.disabled=false;this.textContent='';this.innerHTML='';this.classList={add:x=>this.classes.add(x),remove:x=>this.classes.delete(x),contains:x=>this.classes.has(x),toggle:(x,force)=>{const on=force===undefined?!this.classes.has(x):force;on?this.classes.add(x):this.classes.delete(x);return on}}}
 addEventListener(type,fn){this.handlers[type]=fn}
 setAttribute(key,value){this.attributes[key]=value}
 querySelectorAll(){return []}
 click(){if(!this.disabled)this.handlers.click?.({target:this})}
 matches(){return false}
 scrollIntoView(){}
}
function setup(){
 const ids={};for(const match of html.matchAll(/id="([^"]+)"/g))ids[match[1]]=new Element();
 ids['deck-data'].textContent=JSON.stringify(payload);ids.notes.hidden=true;ids['curve-method'].value='gru_forecaster';
 const slides=Array.from({length:28},(_,i)=>new Element(i===0?'slide active':'slide'));
 const cnn=['baseline','memory'].map((v,i)=>{const e=new Element(i===0?'active':'');e.dataset.cnn=v;return e});
 const curves=['roc','pr'].map((v,i)=>{const e=new Element(i===0?'active':'');e.dataset.curve=v;return e});
 const lines=[new Element(),new Element()];const svg=new Element();svg.querySelectorAll=()=>lines;
 const viewport={clientWidth:1440,clientHeight:832};const body=new Element();const events={};
 const document={body,hidden:false,fullscreenElement:null,documentElement:{style:{setProperty(){}},requestFullscreen:async()=>{}},exitFullscreen:async()=>{},getElementById:id=>ids[id],querySelector:selector=>selector==='.viewport'?viewport:selector==='#replay-chart svg'?svg:null,querySelectorAll:selector=>selector==='.slide'?slides:selector==='[data-cnn]'?cnn:selector==='[data-curve]'?curves:selector==='[data-cnn],[data-curve]'?[...cnn,...curves]:selector==='#replay-chart svg .chart-line'?lines:[],addEventListener:(name,fn)=>events[name]=fn};
 let sequence=0;const intervals=new Map();const location={hash:''};
 const window={matchMedia:()=>({matches:false,addEventListener(){}}),addEventListener(){},print(){}};
 const context={document,window,location,history:{replaceState:(a,b,hash)=>location.hash=hash},performance:{now:()=>0},requestAnimationFrame:()=>{},setTimeout:()=>++sequence,clearTimeout(){},setInterval:fn=>{const id=++sequence;intervals.set(id,fn);return id},clearInterval:id=>intervals.delete(id),console};
 vm.runInNewContext(fs.readFileSync(path.join(root,'deck.js'),'utf8'),context);
 const key=value=>events.keydown({key:value,target:new Element(),preventDefault(){}});
 return {ids,slides,cnn,curves,lines,body,intervals,key};
}
test('deck initializes and keyboard navigation respects both boundaries',()=>{
 const d=setup();assert.equal(d.ids.counter.textContent,'1 / 28');assert.equal(d.ids.previous.disabled,true);
 d.key('ArrowRight');assert.equal(d.ids.counter.textContent,'2 / 28');
 d.key('End');assert.equal(d.ids.counter.textContent,'28 / 28');assert.equal(d.ids.next.disabled,true);
 d.key('Home');assert.equal(d.ids.counter.textContent,'1 / 28');assert.ok(d.ids['evaluation-curve'].innerHTML.includes('<svg'));
});
test('notes and reading mode expose content accessibly',()=>{
 const d=setup();d.key('n');assert.equal(d.ids.notes.hidden,false);assert.ok(d.ids['note-body'].textContent.length>100);
 d.key('Escape');assert.equal(d.ids.notes.hidden,true);d.key('r');assert.ok(d.body.classes.has('reading'));assert.ok(d.slides.every(s=>s.attributes['aria-hidden']==='false'));
 d.key('r');assert.equal(d.body.classes.has('reading'),false);
});
test('reconstruction and curve switches use embedded measured outputs',()=>{
 const d=setup();d.cnn[1].click();assert.equal(d.ids['cnn-verdict'].textContent,payload.cnn_views.memory.verdict);assert.equal(d.ids['cnn-chart'].innerHTML,payload.cnn_views.memory.chart);
 d.curves[1].click();assert.ok(d.ids['evaluation-curve'].innerHTML.includes('Precision'));assert.equal(d.curves[1].attributes['aria-pressed'],'true');
 d.ids['curve-method'].value='tcn_forecaster';d.ids['curve-method'].handlers.change();assert.ok(d.ids['evaluation-curve'].innerHTML.includes('Causal dilated TCN'));
});
test('manual navigation cancels auto-play and saved replay can finish cleanly',()=>{
 const d=setup();d.ids['auto-play'].click();assert.equal(d.ids['auto-play'].attributes['aria-pressed'],'true');assert.equal(d.intervals.size,1);
 d.ids.next.click();assert.equal(d.intervals.size,0);
 d.ids['replay-example'].click();assert.equal(d.intervals.size,1);assert.equal(d.ids['replay-reading'].textContent,String(payload.replay[0].reading));
 for(let i=0;i<payload.replay.length;i++){const fn=[...d.intervals.values()][0];if(fn)fn()}
 assert.equal(d.intervals.size,0);assert.equal(d.ids['replay-reading'].textContent,String(payload.replay.at(-1).reading));assert.ok(d.lines.every(line=>line.style.clipPath==='none'));
});

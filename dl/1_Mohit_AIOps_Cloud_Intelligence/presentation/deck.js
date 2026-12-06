/* Offline slide runtime. All examples are saved model outputs embedded in index.html. */
(() => {
  'use strict';
  const data=JSON.parse(document.getElementById('deck-data').textContent);
  const slides=[...document.querySelectorAll('.slide')];
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
  const controls={previous:document.getElementById('previous'),next:document.getElementById('next'),jump:document.getElementById('jump'),counter:document.getElementById('counter')};
  let current=0,autoTimer=null,replayTimer=null,reading=false;
  function stopReplay(){if(replayTimer!==null){clearInterval(replayTimer);replayTimer=null;document.getElementById('replay-example').textContent='Restart saved replay'}}
  function stopAuto(){if(autoTimer!==null)clearInterval(autoTimer);autoTimer=null;document.getElementById('auto-play').setAttribute('aria-pressed','false');document.getElementById('auto-play').textContent='Auto play'}
  function fit(){
    if(reading)return;
    const viewport=document.querySelector('.viewport');
    document.documentElement.style.setProperty('--scale',Math.max(.1,Math.min(viewport.clientWidth/1440,viewport.clientHeight/810)*.98));
  }
  function counters(slide,immediate=false){
    slide.querySelectorAll('[data-count]').forEach(element=>{
      const value=Number(element.dataset.count),digits=Number(element.dataset.digits||0);
      const write=n=>{element.textContent=n.toLocaleString('en-US',{minimumFractionDigits:digits,maximumFractionDigits:digits})};
      if(immediate||reduced.matches||reading){write(value);return}
      const start=performance.now();
      function tick(now){if(!slide.classList.contains('active'))return;const t=Math.min(1,(now-start)/850);write(value*(1-(1-t)**3));if(t<1)requestAnimationFrame(tick)}
      requestAnimationFrame(tick);
    });
  }
  function notes(){document.getElementById('note-title').textContent=`${current+1}. ${data.titles[current]}`;document.getElementById('note-body').textContent=data.notes[current]}
  function show(index,manual=true){
    if(manual)stopAuto();showCompleteReplay();
    const next=Math.max(0,Math.min(slides.length-1,index));const previous=slides[current];
    if(next!==current){previous.classList.remove('active');previous.classList.add('leaving');setTimeout(()=>previous.classList.remove('leaving'),700)}
    current=next;
    slides.forEach((slide,i)=>{slide.classList.toggle('active',i===current);slide.setAttribute('aria-hidden',reading?'false':String(i!==current))});
    controls.previous.disabled=current===0;controls.next.disabled=current===slides.length-1;
    controls.counter.textContent=`${current+1} / ${slides.length}`;controls.jump.value=String(current);
    document.documentElement.style.setProperty('--progress',`${(current+1)/slides.length*100}%`);
    history.replaceState(null,'',`#slide-${current+1}`);notes();counters(slides[current]);
    if(reading)slides[current].scrollIntoView({behavior:reduced.matches?'auto':'smooth',block:'start'});
  }
  controls.previous.addEventListener('click',()=>show(current-1));controls.next.addEventListener('click',()=>show(current+1));
  controls.jump.addEventListener('change',event=>show(Number(event.target.value)));
  function toggleNotes(force){const aside=document.getElementById('notes');const open=force===undefined?aside.hidden:force;aside.hidden=!open;document.getElementById('notes-toggle').setAttribute('aria-expanded',String(open));notes()}
  document.getElementById('notes-toggle').addEventListener('click',()=>toggleNotes());document.getElementById('close-notes').addEventListener('click',()=>toggleNotes(false));
  function toggleReading(){stopAuto();showCompleteReplay();reading=!reading;document.body.classList.toggle('reading',reading);document.getElementById('reading-toggle').setAttribute('aria-pressed',String(reading));slides.forEach((s,i)=>s.setAttribute('aria-hidden',reading?'false':String(i!==current)));slides.forEach(s=>counters(s,true));if(!reading){fit();show(current)}else slides[current].scrollIntoView({block:'start'})}
  document.getElementById('reading-toggle').addEventListener('click',toggleReading);
  async function fullScreen(){try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{document.getElementById('fullscreen').textContent='Use browser full screen'}}
  document.getElementById('fullscreen').addEventListener('click',fullScreen);
  document.getElementById('auto-play').addEventListener('click',()=>{
    if(autoTimer!==null){stopAuto();return}if(reading)toggleReading();
    document.getElementById('auto-play').setAttribute('aria-pressed','true');document.getElementById('auto-play').textContent='Pause auto';
    autoTimer=setInterval(()=>{if(current>=slides.length-1){stopAuto();return}show(current+1,false)},12000);
  });
  document.getElementById('print').addEventListener('click',()=>window.print());
  window.addEventListener('beforeprint',()=>{stopAuto();stopReplay();slides.forEach(s=>counters(s,true));showCompleteReplay()});
  window.addEventListener('resize',fit);document.addEventListener('fullscreenchange',fit);
  document.addEventListener('keydown',event=>{
    if(event.target.matches('input,select,textarea')||event.target.isContentEditable)return;
    const key=event.key.toLowerCase();
    if([' ','enter'].includes(key)&&event.target.matches('button,a'))return;
    if(key==='escape'){toggleNotes(false);stopAuto();stopReplay();return}
    if(key==='n'){event.preventDefault();toggleNotes();return}if(key==='f'){event.preventDefault();fullScreen();return}
    if(key==='r'){event.preventDefault();toggleReading();return}if(key==='a'){event.preventDefault();document.getElementById('auto-play').click();return}
    if(reading)return;
    if(['arrowright','pagedown',' '].includes(key)){event.preventDefault();show(current+1)}
    else if(['arrowleft','pageup'].includes(key)){event.preventDefault();show(current-1)}
    else if(key==='home'){event.preventDefault();show(0)}else if(key==='end'){event.preventDefault();show(slides.length-1)}
  });
  document.querySelectorAll('[data-cnn]').forEach(button=>button.addEventListener('click',()=>{
    const view=data.cnn_views[button.dataset.cnn];
    document.getElementById('cnn-chart').innerHTML=view.chart;
    document.getElementById('cnn-score').textContent=view.score.toFixed(6);document.getElementById('cnn-ratio').textContent=`${view.ratio.toFixed(2)}×`;document.getElementById('cnn-verdict').textContent=view.verdict;
    document.querySelectorAll('[data-cnn]').forEach(b=>{const selected=b===button;b.classList.toggle('active',selected);b.setAttribute('aria-pressed',String(selected))});
  }));
  let curveKind='roc';
  function renderCurve(){
    const method=document.getElementById('curve-method').value,evaluation=data.curves[method];
    const curve=curveKind==='roc'?evaluation.curves.roc:evaluation.curves.precision_recall;
    const xs=curveKind==='roc'?curve.fpr:curve.recall,ys=curveKind==='roc'?curve.tpr:curve.precision;
    const xTitle=curveKind==='roc'?'False positive rate':'Recall',yTitle=curveKind==='roc'?'True positive rate':'Precision';
    const x=v=>70+v*560,y=v=>310-v*270;
    const escape=text=>String(text).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    let svg=`<svg class="figure" viewBox="0 0 680 370" role="img" aria-label="${escape(data.method_names[method])} ${escape(curveKind)} curve"><title>${escape(data.method_names[method])} ${escape(curveKind)} curve</title>`;
    [0,.25,.5,.75,1].forEach(v=>{svg+=`<line class="gridline" x1="70" x2="630" y1="${y(v)}" y2="${y(v)}"/><text class="axis" x="58" y="${y(v)+5}" text-anchor="end">${v.toFixed(2)}</text><text class="axis" x="${x(v)}" y="335" text-anchor="middle">${v.toFixed(2)}</text>`});
    if(curveKind==='roc')svg+=`<line x1="${x(0)}" y1="${y(0)}" x2="${x(1)}" y2="${y(1)}" stroke="#748697" stroke-dasharray="6 5"/>`;
    svg+=`<polyline class="chart-line draw" pathLength="1" stroke="#356be3" points="${xs.map((v,i)=>`${x(v)},${y(ys[i])}`).join(' ')}"/><text class="axis" x="350" y="365" text-anchor="middle">${xTitle}</text><text class="axis" x="17" y="175" transform="rotate(-90 17 175)" text-anchor="middle">${yTitle}</text></svg>`;
    document.getElementById('evaluation-curve').innerHTML=svg;
    document.getElementById('curve-caption').textContent=`ROC AUC ${evaluation.roc_auc.toFixed(3)} · average precision ${evaluation.average_precision.toFixed(3)} · saved generated-dynamics benchmark, seed 7.`;
  }
  document.querySelectorAll('[data-curve]').forEach(button=>button.addEventListener('click',()=>{curveKind=button.dataset.curve;document.querySelectorAll('[data-curve]').forEach(b=>{const selected=b===button;b.classList.toggle('active',selected);b.setAttribute('aria-pressed',String(selected))});renderCurve()}));
  document.getElementById('curve-method').addEventListener('change',renderCurve);
  function showCompleteReplay(){
    stopReplay();const chart=document.querySelector('#replay-chart svg');if(chart)chart.querySelectorAll('.chart-line').forEach(line=>line.style.clipPath='none');
    const last=data.replay[data.replay.length-1];document.getElementById('replay-reading').textContent=String(last.reading);document.getElementById('replay-ratio').textContent=`${last.ratio.toFixed(2)}×`;
    document.getElementById('replay-example').textContent='Animate saved replay';
  }
  document.getElementById('stop-replay').addEventListener('click',showCompleteReplay);
  document.getElementById('replay-example').addEventListener('click',()=>{
    if(replayTimer!==null){stopReplay();document.getElementById('replay-example').textContent='Restart saved replay';return}
    if(reduced.matches){showCompleteReplay();return}
    let frame=0;const lines=[...document.querySelectorAll('#replay-chart svg .chart-line')];
    function tick(){const point=data.replay[frame];const percent=frame/Math.max(1,data.replay.length-1)*100;lines.forEach(line=>line.style.clipPath=`inset(0 ${100-percent}% 0 0)`);document.getElementById('replay-reading').textContent=String(point.reading);document.getElementById('replay-ratio').textContent=`${point.ratio.toFixed(2)}×`;frame++;if(frame>=data.replay.length)showCompleteReplay()}
    document.getElementById('replay-example').textContent='Pause saved replay';tick();replayTimer=setInterval(tick,240);
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden){stopAuto();stopReplay()}});
  reduced.addEventListener('change',()=>{if(reduced.matches){stopReplay();slides.forEach(s=>counters(s,true))}});
  document.querySelectorAll('[data-cnn],[data-curve]').forEach(button=>button.setAttribute('aria-pressed',String(button.classList.contains('active'))));
  const initial=/^#slide-(\d+)$/.exec(location.hash);fit();renderCurve();show(initial?Number(initial[1])-1:0,false);
})();

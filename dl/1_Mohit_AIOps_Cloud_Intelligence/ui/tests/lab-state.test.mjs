import test from 'node:test';
import assert from 'node:assert/strict';
import {initialAlert,advanceAlert,injectPoint,editWindow,onlyTelemetry} from '../src/lab-state.js';

test('an isolated high window does not open an incident',()=>{
  const initial=initialAlert();const high=advanceAlert(initial,2,13,'t');
  assert.equal(high.active,false);assert.equal(initial.highCount,0);
  const interrupted=advanceAlert(high,.9,14,'t');
  assert.equal(advanceAlert(interrupted,2,15,'t').active,false);
});
test('two high windows open and three low windows clear',()=>{
  let state=initialAlert();state=advanceAlert(state,2,13,'t');state=advanceAlert(state,2,14,'t');
  assert.equal(state.active,true);assert.equal(state.events.length,1);
  state=advanceAlert(state,.5,15,'t');state=advanceAlert(state,.5,16,'t');
  assert.equal(state.active,true);state=advanceAlert(state,.5,17,'t');
  assert.equal(state.active,false);assert.deepEqual(state.events.map(e=>e.type),['ALERT_OPENED','ALERT_CLEARED']);
  assert.equal(state.events[1].samples_since_open,3);
});
test('boundary ratios and nonfinite inputs cannot trigger transitions',()=>{
  let state=initialAlert();state=advanceAlert(state,1,13,'t');state=advanceAlert(state,1,14,'t');
  assert.equal(state.active,false);const ignored=advanceAlert(state,NaN,15,'t');
  assert.equal(ignored.highCount,0);assert.equal(ignored.events.length,0);
});
test('fault injection is bounded and leaves the source unchanged',()=>{
  const point={cpu:95,memory:90,latency:20,sockets:100,timestamp:'t'};
  assert.equal(injectPoint(point,'cpu_spike').cpu,100);
  assert.equal(injectPoint(point,'memory_pressure').memory,100);
  assert.equal(injectPoint(point,'network_pressure').latency,220);
  assert.equal(point.cpu,95);assert.equal(point.latency,20);
});
test('what-if edits only the final six readings and are immutable',()=>{
  const original=Array.from({length:12},()=>({cpu:30,memory:50,latency:20,sockets:100}));
  const edited=editWindow(original,'memory',20);
  assert.deepEqual(edited.slice(0,6),original.slice(0,6));
  assert.ok(edited.slice(6).every(p=>p.memory===70));assert.equal(original[8].memory,50);
  assert.equal(editWindow(original,'memory',100)[8].memory,100);
  assert.equal(editWindow(original,'latency',-100)[8].latency,0);
});
test('replay metadata does not leak into strict telemetry payloads',()=>{
  assert.deepEqual(onlyTelemetry({cpu:1,memory:2,latency:3,sockets:4,timestamp:'t',injected_fault:'none'}),{cpu:1,memory:2,latency:3,sockets:4});
});

test('alert transitions follow the policy supplied with the replay source',()=>{
  const policy={high_ratio:2,low_ratio:.5,open_after_consecutive_high:1,close_after_consecutive_low:1};
  let state=advanceAlert(initialAlert(),1.5,13,'t',policy);
  assert.equal(state.active,false);
  state=advanceAlert(state,3,14,'t',policy);assert.equal(state.active,true);
  state=advanceAlert(state,.3,15,'t',policy);assert.equal(state.active,false);
});

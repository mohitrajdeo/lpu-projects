import test from 'node:test';
import assert from 'node:assert/strict';
import { request, verifyBackend } from '../src/api.js';

test('old backend health tells the user to restart', () => {
  assert.throws(() => verifyBackend({status:'UP'}), /older backend.*Ctrl\+C/);
  assert.equal(verifyBackend({version:'3.0.0'}).version, '3.0.0');
});
test('404 identifies the failed endpoint and recovery', async () => {
  globalThis.fetch = async () => new Response('{"detail":"Not Found"}', {status:404,headers:{'content-type':'application/json'}});
  await assert.rejects(request('/api/demo?scenario=normal'), /does not provide \/api\/demo.*Ctrl\+C/);
});
test('HTML fallback is not treated as a working API', async () => {
  globalThis.fetch = async () => new Response('<html></html>',{headers:{'content-type':'text/html'}});
  await assert.rejects(request('/health'), /without the expected API/);
});
test('offline backend explains how to launch it', async () => {
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(request('/health'), /Cannot reach the backend.*run_aiops.sh/);
});
test('valid API result is returned intact', async () => {
  globalThis.fetch = async () => new Response('{"version":"3.0.0"}',{headers:{'content-type':'application/json'}});
  assert.deepEqual(await request('/health'),{version:'3.0.0'});
});

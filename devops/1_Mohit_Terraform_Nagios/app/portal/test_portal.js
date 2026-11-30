/**
 * Automated Unit Test Suite for Developer Web Portal (Node.js/Express)
 * Course: INT333 DevOps Advance Configuration Management
 * Candidate: Mohit Raj Deo (12323329) | Roll No: 62
 */

const test = require('node:test');
const assert = require('node:assert');
const http = require('node:http');

const PORT = 3001; // Isolated test port
process.env.PORT = PORT;
process.env.RUNNER_HOST = '127.0.0.1';
process.env.RUNNER_PORT = 19010;

let server;

function makeRequest(method, path, body = null) {
    return new Promise((resolve, reject) => {
        const payload = body ? JSON.stringify(body) : null;
        const options = {
            hostname: '127.0.0.1',
            port: PORT,
            path: path,
            method: method,
            headers: {
                'Content-Type': 'application/json',
                ...(payload ? { 'Content-Length': Buffer.byteLength(payload) } : {})
            }
        };

        const req = http.request(options, (res) => {
            let data = '';
            res.on('data', chunk => data += chunk);
            res.on('end', () => {
                let parsed = null;
                try { parsed = JSON.parse(data); } catch (e) { parsed = data; }
                resolve({ status: res.statusCode, body: parsed });
            });
        });

        req.on('error', reject);
        if (payload) req.write(payload);
        req.end();
    });
}

test('Portal Server Lifecycle & API Verification', async (t) => {
    // Start portal app
    await t.test('1. Start Portal Server on Port 3001', async () => {
        server = require('./server.js');
        await new Promise(resolve => setTimeout(resolve, 300));
        assert.ok(true, 'Server started');
    });

    await t.test('2. GET /health - Tier 1 Nagios Health Probe', async () => {
        const res = await makeRequest('GET', '/health');
        assert.strictEqual(res.status, 200);
        assert.strictEqual(res.body.status, 'healthy');
        assert.strictEqual(res.body.service, 'web-portal');
        assert.ok(typeof res.body.uptime === 'number');
    });

    await t.test('3. GET /api/cluster/status - Telemetry Endpoint', async () => {
        const res = await makeRequest('GET', '/api/cluster/status');
        assert.strictEqual(res.status, 200);
        assert.ok(res.body.portal, 'Portal telemetry exists');
        assert.strictEqual(res.body.portal.status, 'UP');
        assert.ok(res.body.runner, 'Runner telemetry exists');
        assert.ok(res.body.stats, 'Execution stats exist');
    });

    await t.test('4. POST /api/chaos/simulate - Fault Injection to kill_runner', async () => {
        const res = await makeRequest('POST', '/api/chaos/simulate', { action: 'kill_runner' });
        assert.strictEqual(res.status, 200);
        assert.strictEqual(res.body.activeMode, 'kill_runner');

        // Confirm cluster status reflects simulated crash
        const statusRes = await makeRequest('GET', '/api/cluster/status');
        assert.strictEqual(statusRes.body.runner.status, 'CRITICAL');
    });

    await t.test('5. POST /api/execute - Blocked when runner is down', async () => {
        const res = await makeRequest('POST', '/api/execute', { language: 'python', code: 'print("test")' });
        assert.strictEqual(res.status, 502);
        assert.strictEqual(res.body.status, 'error');
        assert.match(res.body.error, /Connection refused/);
    });

    await t.test('6. POST /api/chaos/simulate - Restore cluster to normal', async () => {
        const res = await makeRequest('POST', '/api/chaos/simulate', { action: 'normal' });
        assert.strictEqual(res.status, 200);
        assert.strictEqual(res.body.activeMode, 'normal');
    });

    // Cleanup and close test server
    if (server && server.close) {
        await new Promise(resolve => server.close(resolve));
    }
});

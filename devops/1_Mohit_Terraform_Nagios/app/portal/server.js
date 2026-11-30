/**
 * High-Performance Developer Web Portal (Zero-Dependency Node.js Server)
 * Course: INT333 DevOps Advance Configuration Management
 * Candidate: Mohit Raj Deo (12323329) | Roll No: 62
 */

const http = require('http');
const fs = require('fs');
const path = require('path');

const PORT = parseInt(process.env.PORT, 10) || 3000;
const RUNNER_HOST = process.env.RUNNER_HOST || '127.0.0.1';
const RUNNER_PORT = parseInt(process.env.RUNNER_PORT, 10) || 9010;
const PUBLIC_DIR = path.join(__dirname, 'public');

// MIME types table
const MIME_TYPES = {
    '.html': 'text/html; charset=UTF-8',
    '.css': 'text/css; charset=UTF-8',
    '.js': 'application/javascript; charset=UTF-8',
    '.json': 'application/json; charset=UTF-8',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.svg': 'image/svg+xml',
    '.pdf': 'application/pdf',
    '.txt': 'text/plain; charset=UTF-8'
};

// Internal State & Telemetry
let chaosMode = 'normal'; // 'normal' | 'kill_runner' | 'high_latency'
const executionStats = {
    totalRequests: 0,
    successfulRequests: 0,
    failedRequests: 0,
    startTime: Date.now()
};

function readBody(req) {
    return new Promise((resolve, reject) => {
        let body = '';
        req.on('data', chunk => body += chunk);
        req.on('end', () => {
            try {
                resolve(body ? JSON.parse(body) : {});
            } catch (err) {
                resolve({});
            }
        });
        req.on('error', reject);
    });
}

function sendJson(res, statusCode, data) {
    res.writeHead(statusCode, {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type',
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS'
    });
    res.end(JSON.stringify(data));
}

function serveStatic(res, filePath) {
    fs.readFile(filePath, (err, content) => {
        if (err) {
            res.writeHead(404, { 'Content-Type': 'text/plain' });
            res.end('404 Not Found');
            return;
        }
        const ext = path.extname(filePath).toLowerCase();
        const contentType = MIME_TYPES[ext] || 'application/octet-stream';
        res.writeHead(200, { 'Content-Type': contentType });
        res.end(content);
    });
}

const server = http.createServer(async (req, res) => {
    const parsedUrl = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
    const pathname = parsedUrl.pathname;

    // CORS preflight
    if (req.method === 'OPTIONS') {
        res.writeHead(200, {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        });
        res.end();
        return;
    }

    // 1. Tier 1 Nagios Health Endpoint
    if (pathname === '/health' && req.method === 'GET') {
        const uptimeSec = Math.round(process.uptime());
        sendJson(res, 200, {
            status: "healthy",
            uptime: uptimeSec,
            service: "web-portal",
            nodeVersion: process.version,
            timestamp: new Date().toISOString()
        });
        return;
    }

    // 2. Real-Time Cluster Telemetry
    if (pathname === '/api/cluster/status' && req.method === 'GET') {
        const memUsage = process.memoryUsage();
        const startTime = Date.now();

        if (chaosMode === 'kill_runner') {
            sendJson(res, 200, {
                portal: {
                    status: "UP",
                    uptime: Math.round(process.uptime()),
                    memoryMB: (memUsage.heapUsed / 1024 / 1024).toFixed(2),
                    port: PORT
                },
                runner: {
                    status: "CRITICAL",
                    latencyMs: 0,
                    error: "Connection Refused: Daemon socket simulated crash",
                    port: RUNNER_PORT
                },
                chaosMode: chaosMode,
                stats: executionStats
            });
            return;
        }

        const pingReq = http.get(`http://${RUNNER_HOST}:${RUNNER_PORT}/health`, { timeout: 1500 }, (pingRes) => {
            let raw = '';
            pingRes.on('data', chunk => raw += chunk);
            pingRes.on('end', () => {
                const latency = Date.now() - startTime;
                let runnerData = {};
                try { runnerData = JSON.parse(raw); } catch (e) {}

                sendJson(res, 200, {
                    portal: {
                        status: "UP",
                        uptime: Math.round(process.uptime()),
                        memoryMB: (memUsage.heapUsed / 1024 / 1024).toFixed(2),
                        port: PORT
                    },
                    runner: {
                        status: pingRes.statusCode === 200 ? "UP" : "DEGRADED",
                        latencyMs: latency,
                        details: runnerData,
                        port: RUNNER_PORT
                    },
                    chaosMode: chaosMode,
                    stats: executionStats
                });
            });
        });

        pingReq.on('error', (err) => {
            sendJson(res, 200, {
                portal: {
                    status: "UP",
                    uptime: Math.round(process.uptime()),
                    memoryMB: (memUsage.heapUsed / 1024 / 1024).toFixed(2),
                    port: PORT
                },
                runner: {
                    status: "DOWN",
                    latencyMs: 0,
                    error: `Socket unreachable: ${err.message}`,
                    port: RUNNER_PORT
                },
                chaosMode: chaosMode,
                stats: executionStats
            });
        });

        pingReq.on('timeout', () => {
            pingReq.destroy();
            sendJson(res, 200, {
                portal: {
                    status: "UP",
                    uptime: Math.round(process.uptime()),
                    memoryMB: (memUsage.heapUsed / 1024 / 1024).toFixed(2),
                    port: PORT
                },
                runner: {
                    status: "TIMEOUT",
                    latencyMs: 1500,
                    error: "Socket health check timed out (>1500ms)",
                    port: RUNNER_PORT
                },
                chaosMode: chaosMode,
                stats: executionStats
            });
        });
        return;
    }

    // 3. Chaos Simulation Controller
    if (pathname === '/api/chaos/simulate' && req.method === 'POST') {
        const body = await readBody(req);
        const action = body.action || 'normal';
        if (['normal', 'kill_runner', 'high_latency'].includes(action)) {
            chaosMode = action;
            sendJson(res, 200, {
                status: "success",
                message: `Chaos state updated to: ${chaosMode}`,
                activeMode: chaosMode
            });
        } else {
            sendJson(res, 400, { error: "Invalid chaos action. Use: normal | kill_runner | high_latency" });
        }
        return;
    }

    // 4. Code Execution Proxy (Port 9010)
    if (pathname === '/api/execute' && req.method === 'POST') {
        executionStats.totalRequests++;

        if (chaosMode === 'kill_runner') {
            executionStats.failedRequests++;
            sendJson(res, 502, {
                status: "error",
                error: `Connection refused: Backend Code Runner daemon on port ${RUNNER_PORT} is terminated. [Nagios Tier 2 Flag: CRITICAL]`
            });
            return;
        }

        const body = await readBody(req);
        const payload = JSON.stringify(body);

        const options = {
            hostname: RUNNER_HOST,
            port: RUNNER_PORT,
            path: '/',
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Content-Length': Buffer.byteLength(payload)
            },
            timeout: 6000
        };

        const runnerReq = http.request(options, (runnerRes) => {
            let responseData = '';
            runnerRes.on('data', chunk => responseData += chunk);
            runnerRes.on('end', () => {
                const sendResponse = () => {
                    try {
                        const parsed = JSON.parse(responseData);
                        if (runnerRes.statusCode === 200) {
                            executionStats.successfulRequests++;
                        } else {
                            executionStats.failedRequests++;
                        }
                        sendJson(res, runnerRes.statusCode, parsed);
                    } catch (e) {
                        executionStats.failedRequests++;
                        sendJson(res, 500, { error: "Invalid JSON response from code runner", raw: responseData });
                    }
                };

                if (chaosMode === 'high_latency') {
                    setTimeout(sendResponse, 450);
                } else {
                    sendResponse();
                }
            });
        });

        runnerReq.on('error', (err) => {
            executionStats.failedRequests++;
            sendJson(res, 502, {
                status: "error",
                error: `Failed to connect to Code Runner daemon at ${RUNNER_HOST}:${RUNNER_PORT}. Is it running? Details: ${err.message}`
            });
        });

        runnerReq.on('timeout', () => {
            executionStats.failedRequests++;
            runnerReq.destroy();
            sendJson(res, 504, { status: "error", error: "Gateway Timeout: Backend runner exceeded 6-second execution threshold." });
        });

        runnerReq.write(payload);
        runnerReq.end();
        return;
    }

    // 5. Static File Serving
    let safePath = path.normalize(pathname).replace(/^(\.\.[\/\\])+/, '');
    if (safePath === '/' || safePath === '\\') safePath = '/index.html';
    const targetFile = path.join(PUBLIC_DIR, safePath);

    // Fallback for diagram image
    if (pathname === '/diagram_mohit_architecture.png') {
        const diagramPath = path.join(__dirname, '../../final_report/diagram_mohit_architecture.png');
        if (fs.existsSync(diagramPath)) {
            serveStatic(res, diagramPath);
            return;
        }
    }

    // Fallback for PDF report
    if (pathname === '/FINAL_PROJECT_REPORT.pdf') {
        const pdfPath = path.join(__dirname, '../../final_report/FINAL_PROJECT_REPORT.pdf');
        if (fs.existsSync(pdfPath)) {
            serveStatic(res, pdfPath);
            return;
        }
    }

    serveStatic(res, targetFile);
});

server.listen(PORT, '0.0.0.0', () => {
    console.log(`[PORTAL] Developer Web Portal running on http://0.0.0.0:${PORT} (Zero-Dependency)`);
    console.log(`[PORTAL] Forwarding code execution requests to ${RUNNER_HOST}:${RUNNER_PORT}`);
});

module.exports = server;

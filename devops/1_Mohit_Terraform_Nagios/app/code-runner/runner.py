#!/usr/bin/env python3
"""
Port 9010 Autonomous Backend Code Execution Daemon
INT333 Capstone Project - Mohit Raj Deo (12323329) | Roll No: 62
School of Computer Science & Engineering, Lovely Professional University
"""

import http.server
import socketserver
import json
import subprocess
import time
import sys
import os
import collections

PORT = 9010
MAX_CODE_BYTES = 64 * 1024  # 64 KB limit
DEFAULT_TIMEOUT_SEC = 4
MAX_TIMEOUT_SEC = 10

# Thread-safe in-memory execution stats
stats = {
    "total_executions": 0,
    "successful_executions": 0,
    "failed_executions": 0,
    "timed_out_executions": 0,
    "start_time": time.time(),
    "history": collections.deque(maxlen=15)
}

class SandboxedRunnerHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Keep daemon logs clean
        sys.stderr.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {self.address_string()} - {format % args}\n")

    def do_HEAD(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()

    def do_GET(self):
        if self.path in ('/health', '/', '/status'):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            uptime_sec = round(time.time() - stats["start_time"], 1)
            payload = {
                "service": "code-execution-engine",
                "port": PORT,
                "status": "healthy",
                "version": "2.0.0",
                "system": sys.platform,
                "uptimeSeconds": uptime_sec,
                "totalExecutions": stats["total_executions"],
                "recentHistory": list(stats["history"])
            }
            self.wfile.write(json.dumps(payload).encode('utf-8'))

        elif self.path == '/metrics':
            # Prometheus / AIOps Scrape Endpoint
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; version=0.0.4')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            uptime = time.time() - stats["start_time"]
            lines = [
                "# HELP runner_uptime_seconds Daemon uptime in seconds",
                "# TYPE runner_uptime_seconds gauge",
                f"runner_uptime_seconds {uptime:.2f}",
                "# HELP runner_executions_total Total code executions processed",
                "# TYPE runner_executions_total counter",
                f"runner_executions_total {stats['total_executions']}",
                "# HELP runner_success_total Successful executions",
                "# TYPE runner_success_total counter",
                f"runner_success_total {stats['successful_executions']}",
                "# HELP runner_timeout_total Executions exceeding timeout",
                "# TYPE runner_timeout_total counter",
                f"runner_timeout_total {stats['timed_out_executions']}"
            ]
            self.wfile.write("\n".join(lines).encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > MAX_CODE_BYTES:
            self.send_response(413)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"status": "error", "error": "Payload exceeds 64KB maximum limit"}).encode('utf-8'))
            return

        post_data = self.rfile.read(content_length)

        try:
            req = json.loads(post_data.decode('utf-8'))
            lang = req.get('language', 'python').lower().strip()
            code = req.get('code', '')
            timeout_sec = min(int(req.get('timeout', DEFAULT_TIMEOUT_SEC)), MAX_TIMEOUT_SEC)

            start_time = time.time()

            # Sanitize environment variables passed to sandboxed child process
            safe_env = {
                "PATH": os.environ.get("PATH", ""),
                "PYTHONIOENCODING": "utf-8",
                "LANG": "C.UTF-8"
            }

            if lang == 'python' or lang == 'py':
                cmd = [sys.executable, '-c', code]
            elif lang == 'javascript' or lang == 'js' or lang == 'node':
                cmd = ['node', '-e', code]
            elif lang == 'bash' or lang == 'sh':
                cmd = ['bash', '-c', code]
            else:
                cmd = [sys.executable, '-c', code]

            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout_sec,
                env=safe_env
            )
            exec_time = round((time.time() - start_time) * 1000, 2)

            stats["total_executions"] += 1
            if proc.returncode == 0:
                stats["successful_executions"] += 1
            else:
                stats["failed_executions"] += 1

            history_entry = {
                "time": time.strftime("%H:%M:%S"),
                "language": lang,
                "exitCode": proc.returncode,
                "latencyMs": exec_time
            }
            stats["history"].append(history_entry)

            res = {
                "status": "success",
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "exitCode": proc.returncode,
                "executionTimeMs": exec_time,
                "language": lang
            }
            code_status = 200

        except subprocess.TimeoutExpired:
            stats["total_executions"] += 1
            stats["timed_out_executions"] += 1
            stats["history"].append({
                "time": time.strftime("%H:%M:%S"),
                "language": req.get("language", "unknown"),
                "exitCode": 124,
                "latencyMs": timeout_sec * 1000
            })
            res = {
                "status": "timeout",
                "error": f"Execution timed out (exceeded limit of {timeout_sec} seconds)",
                "exitCode": 124
            }
            code_status = 408

        except Exception as e:
            stats["total_executions"] += 1
            stats["failed_executions"] += 1
            res = {
                "status": "error",
                "error": str(e),
                "exitCode": 1
            }
            code_status = 500

        self.send_response(code_status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(res).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

if __name__ == '__main__':
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), SandboxedRunnerHandler) as server:
        print(f"[RUNNER] Code Execution Daemon active on 0.0.0.0:{PORT} (v2.0.0)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[RUNNER] Shutting down daemon gracefully...")

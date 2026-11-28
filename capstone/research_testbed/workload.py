"""Small HTTP workload for a dedicated, disposable research namespace.

Fault controls are intentionally local to the pod and must not be exposed
outside the research cluster. A restart clears the injected state.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
import time

lock = threading.Lock()
state = {"fault": False, "requests": 0}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        with lock:
            state["requests"] += 1
            fault = state["fault"]
            count = state["requests"]
        if self.path == "/service":
            code = 503 if fault else 200
            payload = {"healthy": not fault, "requests": count, "pod": os.getenv("HOSTNAME")}
        elif self.path == "/state":
            code, payload = 200, {"fault": fault, "requests": count}
        else:
            code, payload = 404, {"error": "not found"}
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/inject":
            self.send_error(404)
            return
        with lock:
            state["fault"] = True
        self.send_response(204)
        self.end_headers()

    def log_message(self, fmt, *args):
        print(f"{time.time():.6f} {self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8080"))), Handler).serve_forever()

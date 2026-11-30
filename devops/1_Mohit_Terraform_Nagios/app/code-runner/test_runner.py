#!/usr/bin/env python3
"""
Unit Test Suite for Code Runner Daemon (Port 9010)
Course: INT333 DevOps Advance Configuration Management
Author: Mohit Raj Deo (12323329)
"""

import unittest
import threading
import http.client
import json
import time
import socketserver
import sys
import os

# Import runner module
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from runner import SandboxedRunnerHandler

TEST_PORT = 19010

class TestCodeRunnerDaemon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        socketserver.TCPServer.allow_reuse_address = True
        cls.server = socketserver.TCPServer(("127.0.0.1", TEST_PORT), SandboxedRunnerHandler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        time.sleep(0.3)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _post(self, path, payload):
        conn = http.client.HTTPConnection("127.0.0.1", TEST_PORT, timeout=5)
        headers = {'Content-Type': 'application/json'}
        body = json.dumps(payload)
        conn.request("POST", path, body=body, headers=headers)
        res = conn.getresponse()
        data = res.read().decode('utf-8')
        conn.close()
        return res.status, json.loads(data)

    def _get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", TEST_PORT, timeout=5)
        conn.request("GET", path)
        res = conn.getresponse()
        data = res.read().decode('utf-8')
        conn.close()
        return res.status, json.loads(data)

    def test_01_health_endpoint(self):
        status, body = self._get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body.get("status"), "healthy")
        self.assertEqual(body.get("service"), "code-execution-engine")

    def test_02_python_execution(self):
        status, body = self._post("/", {
            "language": "python",
            "code": "print('DevOps Automation OK - INT333')"
        })
        self.assertEqual(status, 200)
        self.assertEqual(body.get("status"), "success")
        self.assertIn("DevOps Automation OK - INT333", body.get("stdout", ""))
        self.assertEqual(body.get("exitCode"), 0)

    def test_03_python_math_computation(self):
        status, body = self._post("/", {
            "language": "python",
            "code": "a = 21\nb = 2\nprint(f'Result={a*b}')"
        })
        self.assertEqual(status, 200)
        self.assertIn("Result=42", body.get("stdout", ""))

    def test_04_execution_timeout(self):
        status, body = self._post("/", {
            "language": "python",
            "code": "import time\ntime.sleep(10)",
            "timeout": 1
        })
        self.assertEqual(status, 408)
        self.assertEqual(body.get("status"), "timeout")

    def test_05_runtime_error_reporting(self):
        status, body = self._post("/", {
            "language": "python",
            "code": "raise ValueError('Intentional error for test')"
        })
        self.assertEqual(status, 200)
        self.assertNotEqual(body.get("exitCode"), 0)
        self.assertIn("ValueError", body.get("stderr", ""))

if __name__ == '__main__':
    unittest.main()

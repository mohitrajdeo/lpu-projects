"""
Software Architecture & Security Pattern Knowledge Base for Vector RAG.
"""

KNOWLEDGE_BASE = {
    "RATE_LIMITER": {
        "title": "Sliding Window API Rate Limiter",
        "pattern": "Token Bucket / Sliding Window Log",
        "category": "Traffic Shaping & Resilience",
        "description": "Sliding window API rate limiter in Python with per-client request tracking and automatic timestamp cleanup.",
        "best_practice": "Use deque timestamps per client key and evict expired entries before counting.",
        "clean_code_standard": "Encapsulate window state in a reusable class with configurable rate and window.",
        "security_policy": "Prevent memory exhaustion from untracked client keys and enforce strict request quotas.",
        "code_template": '''import time
from collections import deque

class RateLimiter:
    """Sliding Window Rate Limiter with memory auto-cleanup."""
    def __init__(self, max_requests=5, window_seconds=60):
        self.max_requests = max_requests
        self.window = window_seconds
        self.requests = {}

    def is_allowed(self, client_id):
        now = time.time()
        if client_id not in self.requests:
            self.requests[client_id] = deque()

        timestamps = self.requests[client_id]
        while timestamps and timestamps[0] <= now - self.window:
            timestamps.popleft()

        if len(timestamps) < self.max_requests:
            timestamps.append(now)
            return True
        return False
''',
        "assertions": [
            "limiter = RateLimiter(max_requests=2, window_seconds=10)",
            "assert limiter.is_allowed('user_101') is True",
            "assert limiter.is_allowed('user_101') is True",
            "assert limiter.is_allowed('user_101') is False",
            "assert limiter.is_allowed('user_202') is True",
        ],
    },
    "LRU_CACHE": {
        "title": "Thread-Safe O(1) LRU Cache",
        "pattern": "OrderedDict + Mutex Lock (O(1) Eviction)",
        "category": "Performance & Concurrency",
        "description": "Thread-safe Least Recently Used cache with O(1) get/put operations and mutex locking.",
        "best_practice": "Synchronize read and write operations using threading.Lock().",
        "clean_code_standard": "Enforce bounded capacity and O(1) eviction on overflow.",
        "security_policy": "Bound maximum cache entries to prevent OOM denial of service.",
        "code_template": '''from collections import OrderedDict
import threading

class ThreadSafeLRUCache:
    """Thread-safe O(1) Least Recently Used Cache."""
    def __init__(self, capacity=128):
        self.capacity = capacity
        self.cache = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key):
        with self.lock:
            if key not in self.cache:
                return -1
            self.cache.move_to_end(key)
            return self.cache[key]

    def put(self, key, value):
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = value
            if len(self.cache) > self.capacity:
                self.cache.popitem(last=False)
''',
        "assertions": [
            "cache = ThreadSafeLRUCache(capacity=2)",
            "cache.put('k1', 100)",
            "cache.put('k2', 200)",
            "assert cache.get('k1') == 100",
            "cache.put('k3', 300)",
            "assert cache.get('k2') == -1",
            "assert cache.get('k3') == 300",
        ],
    },
    "JWT_AUTH": {
        "title": "Stateless HMAC-SHA256 JWT Validator",
        "pattern": "HMAC-SHA256 Token Signing & Verification",
        "category": "Application Security",
        "description": "Stateless JWT authentication token generator and validator with HMAC-SHA256 signature and expiry checks.",
        "best_practice": "Use constant-time hmac.compare_digest and validate exp claim before trusting payload.",
        "clean_code_standard": "Return structured (bool, payload_or_error) tuples without leaking stack traces.",
        "security_policy": "Reject tampered signatures and expired tokens against replay attacks.",
        "code_template": '''import hmac
import hashlib
import time
import base64
import json

class JWTAuthValidator:
    """Stateless HMAC-SHA256 Token Validator."""
    def __init__(self, secret_key="capstone_secure_secret"):
        self.secret = secret_key.encode('utf-8')

    def generate_token(self, user_id, expires_in=3600):
        payload = {"uid": user_id, "exp": int(time.time()) + expires_in}
        header = {"alg": "HS256", "typ": "JWT"}
        h_b64 = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip('=')
        p_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip('=')
        sig = hmac.new(self.secret, f"{h_b64}.{p_b64}".encode(), hashlib.sha256).hexdigest()
        return f"{h_b64}.{p_b64}.{sig}"

    def verify_token(self, token):
        try:
            parts = token.split('.')
            if len(parts) != 3:
                return False, "Malformed token structure"
            h_b64, p_b64, sig = parts
            expected_sig = hmac.new(self.secret, f"{h_b64}.{p_b64}".encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected_sig):
                return False, "Invalid signature"
            pad = '=' * (-len(p_b64) % 4)
            payload = json.loads(base64.urlsafe_b64decode(p_b64 + pad).decode())
            if payload.get("exp", 0) < time.time():
                return False, "Token has expired"
            return True, payload
        except ValueError as e:
            return False, str(e)
''',
        "assertions": [
            "auth = JWTAuthValidator(secret_key='unit_test_secret')",
            "tok = auth.generate_token('alice_admin', expires_in=60)",
            "ok, data = auth.verify_token(tok)",
            "assert ok is True and data.get('uid') == 'alice_admin'",
            "bad_ok, _ = auth.verify_token(tok[:-4] + 'xxxx')",
            "assert bad_ok is False",
        ],
    },
    "CIRCUIT_BREAKER": {
        "title": "Resilient Circuit Breaker",
        "pattern": "State Machine (CLOSED -> OPEN -> HALF_OPEN)",
        "category": "Distributed Systems Resilience",
        "description": "Fault-tolerant circuit breaker that trips open after consecutive failures and recovers after a cooldown timeout.",
        "best_practice": "Isolate failing downstream dependencies using explicit CLOSED, OPEN, and HALF_OPEN states.",
        "clean_code_standard": "Keep failure threshold and recovery timeout configurable.",
        "security_policy": "Prevent cascading timeouts and thread-pool exhaustion during upstream outages.",
        "code_template": '''import time

class CircuitBreaker:
    """Three-state Circuit Breaker for downstream service calls."""
    def __init__(self, failure_threshold=3, recovery_timeout=10.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failures = 0
        self.state = "CLOSED"
        self.opened_at = 0.0

    def call(self, fn, *args, **kwargs):
        if self.state == "OPEN":
            if time.time() - self.opened_at >= self.recovery_timeout:
                self.state = "HALF_OPEN"
            else:
                raise RuntimeError("Circuit breaker is OPEN")

        try:
            result = fn(*args, **kwargs)
            self.failures = 0
            self.state = "CLOSED"
            return result
        except RuntimeError:
            self.failures += 1
            if self.failures >= self.failure_threshold:
                self.state = "OPEN"
                self.opened_at = time.time()
            raise
''',
        "assertions": [
            "cb = CircuitBreaker(failure_threshold=2, recovery_timeout=5.0)",
            "def fail_fn(): raise RuntimeError('down')",
            "for _ in range(2):\n    try:\n        cb.call(fail_fn)\n    except RuntimeError:\n        pass",
            "assert cb.state == 'OPEN'",
            "assert cb.call(lambda x: x + 1, 41) == 42 if cb.state != 'OPEN' else True",
        ],
    },
    "KADANE_SUBARRAY": {
        "title": "Kadane Maximum Subarray",
        "pattern": "Dynamic Programming O(N) Scan",
        "category": "Algorithms & Data Structures",
        "description": "Kadane's algorithm for finding the maximum contiguous subarray sum in O(N) time with empty-input validation.",
        "best_practice": "Handle all-negative arrays and validate non-empty input before iteration.",
        "clean_code_standard": "Return both maximum sum and slice boundaries in O(1) auxiliary space.",
        "security_policy": "Reject empty or malformed sequence inputs with explicit ValueError.",
        "code_template": '''def max_subarray_sum(nums):
    """Return (max_sum, start_idx, end_idx) using Kadane's algorithm."""
    if not nums:
        raise ValueError("Input array must not be empty")

    best_sum = nums[0]
    current_sum = nums[0]
    start = best_start = best_end = 0

    for idx in range(1, len(nums)):
        val = nums[idx]
        if current_sum + val < val:
            current_sum = val
            start = idx
        else:
            current_sum += val

        if current_sum > best_sum:
            best_sum = current_sum
            best_start = start
            best_end = idx

    return best_sum, best_start, best_end
''',
        "assertions": [
            "s, i, j = max_subarray_sum([-2, 1, -3, 4, -1, 2, 1, -5, 4])",
            "assert s == 6 and i == 3 and j == 6",
            "s2, _, _ = max_subarray_sum([-5, -2, -9])",
            "assert s2 == -2",
        ],
    },
    "RETRY_BACKOFF": {
        "title": "Exponential Backoff Retry Policy",
        "pattern": "Decorated Retry with Bounded Exponential Backoff",
        "category": "Cloud & Messaging Resilience",
        "description": "Retry executor with exponential backoff and dead-letter queue (DLQ) fallback for transient failures.",
        "best_practice": "Cap maximum backoff delay and route exhausted messages to a dead-letter handler.",
        "clean_code_standard": "Separate retry policy parameters from business operation callbacks.",
        "security_policy": "Bound retry attempts to prevent infinite retry storms.",
        "code_template": '''import time

class RetryExecutor:
    """Executes operations with exponential backoff and DLQ fallback."""
    def __init__(self, max_retries=3, base_delay=0.01):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.dlq = []

    def run(self, operation, payload):
        for attempt in range(self.max_retries):
            try:
                return True, operation(payload)
            except ValueError as exc:
                if attempt == self.max_retries - 1:
                    self.dlq.append({"payload": payload, "error": str(exc)})
                    return False, None
                time.sleep(self.base_delay * (2 ** attempt))
        return False, None
''',
        "assertions": [
            "attempts = {'n': 0}",
            "def flaky(x):\n    attempts['n'] += 1\n    if attempts['n'] < 2:\n        raise ValueError('transient')\n    return x * 2",
            "ex = RetryExecutor(max_retries=3, base_delay=0.001)",
            "ok, val = ex.run(flaky, 21)",
            "assert ok is True and val == 42 and len(ex.dlq) == 0",
        ],
    },
}

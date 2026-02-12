"""
Payment Service — Sample REST API for Cloud Incident Simulator
Endpoints:
  /health  — Health check (returns 200 OK)
  /ready   — Readiness check
  /load    — CPU-intensive endpoint (simulates real work)
  /error   — Always returns 500 (for chaos testing)
  /metrics — Prometheus metrics endpoint
  /        — Service info
"""

from flask import Flask, jsonify, request
import time
import random
import threading
import os
from prometheus_client import (
    Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
)

app = Flask(__name__)

# ── Prometheus Metrics ───────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"]
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)
ACTIVE_REQUESTS = Gauge("http_active_requests", "Active HTTP requests")
APP_INFO = Gauge("app_info", "Application info", ["version", "pod_name"])

POD_NAME = os.environ.get("POD_NAME", "payment-service-local")
APP_VERSION = os.environ.get("APP_VERSION", "2.3.1")
APP_INFO.labels(version=APP_VERSION, pod_name=POD_NAME).set(1)

# ── Simulated state ─────────────────────────────────────────────────────────
db_healthy = True
redis_healthy = True
error_rate = 0.0  # 0.0 to 1.0


@app.before_request
def before():
    request._start_time = time.time()
    ACTIVE_REQUESTS.inc()


@app.after_request
def after(response):
    latency = time.time() - getattr(request, "_start_time", time.time())
    endpoint = request.path
    REQUEST_COUNT.labels(request.method, endpoint, response.status_code).inc()
    REQUEST_LATENCY.labels(endpoint).observe(latency)
    ACTIVE_REQUESTS.dec()
    return response


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return jsonify({
        "service": "payment-service",
        "version": APP_VERSION,
        "pod": POD_NAME,
        "status": "running",
        "endpoints": ["/health", "/ready", "/load", "/error", "/metrics",
                      "/simulate/db-failure", "/simulate/high-latency",
                      "/simulate/error-rate/<float:rate>"]
    })


@app.route("/health")
def health():
    """Liveness probe — is the process alive?"""
    return jsonify({"status": "healthy", "pod": POD_NAME}), 200


@app.route("/ready")
def ready():
    """Readiness probe — can it serve traffic?"""
    if not db_healthy:
        return jsonify({"status": "not ready", "reason": "database unavailable"}), 503
    if not redis_healthy:
        return jsonify({"status": "not ready", "reason": "redis unavailable"}), 503
    return jsonify({"status": "ready", "pod": POD_NAME}), 200


@app.route("/load")
def load():
    """CPU-intensive endpoint — simulates real payment processing."""
    # Simulate variable work
    iterations = random.randint(100000, 500000)
    result = 0
    for i in range(iterations):
        result += i * i
    time.sleep(random.uniform(0.01, 0.1))

    # Random failure based on error_rate
    if random.random() < error_rate:
        return jsonify({"error": "payment processing failed",
                        "pod": POD_NAME}), 500

    return jsonify({
        "status": "processed",
        "iterations": iterations,
        "pod": POD_NAME,
        "processing_time_ms": round((time.time() - request._start_time) * 1000, 2)
    })


@app.route("/error")
def error():
    """Always returns 500 — for testing error detection."""
    return jsonify({
        "error": "intentional error for chaos testing",
        "pod": POD_NAME
    }), 500


@app.route("/metrics")
def metrics():
    """Prometheus metrics endpoint."""
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


# ── Chaos simulation triggers ───────────────────────────────────────────────

@app.route("/simulate/db-failure", methods=["POST"])
def simulate_db_failure():
    """Simulate database connection failure."""
    global db_healthy
    db_healthy = False
    # Auto-recover after 60s
    def recover():
        global db_healthy
        time.sleep(60)
        db_healthy = True
    threading.Thread(target=recover, daemon=True).start()
    return jsonify({"simulation": "db-failure", "duration": "60s"})


@app.route("/simulate/high-latency", methods=["POST"])
def simulate_high_latency():
    """Simulate high latency responses."""
    time.sleep(random.uniform(3.0, 8.0))
    return jsonify({"simulation": "high-latency", "pod": POD_NAME})


@app.route("/simulate/error-rate/<float:rate>", methods=["POST"])
def simulate_error_rate(rate):
    """Set error rate (0.0 to 1.0)."""
    global error_rate
    error_rate = max(0.0, min(1.0, rate))
    return jsonify({"simulation": "error-rate", "rate": error_rate})


@app.route("/simulate/memory-leak", methods=["POST"])
def simulate_memory_leak():
    """Simulate memory leak by allocating large lists."""
    leak = []
    for _ in range(100):
        leak.append("x" * 1024 * 1024)  # ~100MB
    time.sleep(5)
    return jsonify({"simulation": "memory-leak", "allocated_mb": len(leak)})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)

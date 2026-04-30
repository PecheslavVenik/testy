#!/usr/bin/env python3
import json
import os
import random
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


APP_NAME = os.getenv("APP_NAME", "platform-lab-api")
APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")
PORT = int(os.getenv("PORT", "8080"))
API_TOKEN = os.getenv("API_TOKEN", "dev-token")
FAIL_READY = os.getenv("FAIL_READY", "false").lower() == "true"
READY_DELAY_SECONDS = int(os.getenv("READY_DELAY_SECONDS", "0"))
ERROR_RATE = float(os.getenv("ERROR_RATE", "0"))
INSTANCE_ID = os.getenv("INSTANCE_ID", socket.gethostname())
STARTED_AT = time.time()

REQUESTS = {}
ORDERS = [
    {"id": 1, "customer": "alice", "status": "paid", "amount": 1200},
    {"id": 2, "customer": "bob", "status": "pending", "amount": 450},
]


def now_ms():
    return int(time.time() * 1000)


def log(event, **fields):
    entry = {
        "ts": now_ms(),
        "app": APP_NAME,
        "version": APP_VERSION,
        "env": ENVIRONMENT,
        "instance": INSTANCE_ID,
        "event": event,
    }
    entry.update(fields)
    print(json.dumps(entry, ensure_ascii=False), flush=True)


def is_ready():
    if FAIL_READY:
        return False
    return time.time() - STARTED_AT >= READY_DELAY_SECONDS


def record(method, path, status):
    key = (method, path, str(status))
    REQUESTS[key] = REQUESTS.get(key, 0) + 1


def parse_json_body(handler):
    length = int(handler.headers.get("Content-Length", "0"))
    raw_body = handler.rfile.read(length)
    if not raw_body:
        return {}
    return json.loads(raw_body)


class Handler(BaseHTTPRequestHandler):
    server_version = "platform-lab-api"

    def do_GET(self):
        path = urlparse(self.path).path

        if self.should_fail(path):
            return self.send_json(500, {"error": "simulated internal error"})

        if path == "/":
            return self.send_json(200, {
                "app": APP_NAME,
                "version": APP_VERSION,
                "environment": ENVIRONMENT,
                "instance": INSTANCE_ID,
                "uptime_seconds": int(time.time() - STARTED_AT),
                "message": "platform lab api is running",
            })

        if path == "/healthz":
            return self.send_json(200, {"status": "ok"})

        if path == "/readyz":
            if not is_ready():
                return self.send_json(503, {"status": "not ready"})
            return self.send_json(200, {"status": "ready"})

        if path == "/api/v1/orders":
            return self.send_json(200, {"orders": ORDERS})

        if path.startswith("/api/v1/orders/"):
            return self.get_order(path)

        if path == "/-/config":
            return self.send_json(200, {
                "app_name": APP_NAME,
                "app_version": APP_VERSION,
                "environment": ENVIRONMENT,
                "instance_id": INSTANCE_ID,
                "ready_delay_seconds": READY_DELAY_SECONDS,
                "fail_ready": FAIL_READY,
                "error_rate": ERROR_RATE,
            })

        if path == "/metrics":
            return self.send_metrics()

        return self.send_json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path

        if self.should_fail(path):
            return self.send_json(500, {"error": "simulated internal error"})

        if path != "/api/v1/orders":
            return self.send_json(404, {"error": "not found"})

        auth = self.headers.get("Authorization", "")
        if auth != f"Bearer {API_TOKEN}":
            return self.send_json(401, {"error": "unauthorized"})

        try:
            payload = parse_json_body(self)
        except json.JSONDecodeError:
            return self.send_json(400, {"error": "invalid json"})

        customer = str(payload.get("customer", "unknown")).strip() or "unknown"
        amount = payload.get("amount", 0)

        if not isinstance(amount, (int, float)) or amount < 0:
            return self.send_json(400, {"error": "amount must be a positive number"})

        order = {
            "id": len(ORDERS) + 1,
            "customer": customer,
            "status": "created",
            "amount": amount,
        }
        ORDERS.append(order)

        return self.send_json(201, order)

    def get_order(self, path):
        order_id_raw = path.removeprefix("/api/v1/orders/")
        try:
            order_id = int(order_id_raw)
        except ValueError:
            return self.send_json(400, {"error": "order id must be an integer"})

        for order in ORDERS:
            if order["id"] == order_id:
                return self.send_json(200, order)

        return self.send_json(404, {"error": "order not found"})

    def should_fail(self, path):
        if path in {"/healthz", "/readyz", "/metrics"}:
            return False
        return ERROR_RATE > 0 and random.random() < ERROR_RATE

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        record(self.command, urlparse(self.path).path, status)

    def send_metrics(self):
        uptime = int(time.time() - STARTED_AT)
        ready = 1 if is_ready() else 0
        lines = [
            "# HELP app_info Application build information",
            "# TYPE app_info gauge",
            f'app_info{{name="{APP_NAME}",version="{APP_VERSION}",environment="{ENVIRONMENT}",instance="{INSTANCE_ID}"}} 1',
            "# HELP app_uptime_seconds Application uptime in seconds",
            "# TYPE app_uptime_seconds gauge",
            f"app_uptime_seconds {uptime}",
            "# HELP app_ready Application readiness state, 1 means ready",
            "# TYPE app_ready gauge",
            f"app_ready {ready}",
            "# HELP app_orders_total Total orders stored in memory",
            "# TYPE app_orders_total gauge",
            f"app_orders_total {len(ORDERS)}",
            "# HELP app_requests_total Total HTTP requests",
            "# TYPE app_requests_total counter",
        ]

        for (method, path, status), count in sorted(REQUESTS.items()):
            lines.append(
                f'app_requests_total{{method="{method}",path="{path}",status="{status}"}} {count}'
            )

        body = ("\n".join(lines) + "\n").encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        record(self.command, urlparse(self.path).path, 200)

    def log_message(self, fmt, *args):
        log(
            "http_request",
            remote_addr=self.client_address[0],
            method=self.command,
            path=urlparse(self.path).path,
            message=fmt % args,
        )


def run():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    log("server_started", listen="0.0.0.0", port=PORT)
    server.serve_forever()


if __name__ == "__main__":
    run()

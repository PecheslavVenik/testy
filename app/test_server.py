import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

import server


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")

        conn.request(method, path, body=payload, headers=headers or {})
        response = conn.getresponse()
        raw = response.read()
        content_type = response.getheader("Content-Type", "")

        if "application/json" in content_type:
            data = json.loads(raw.decode("utf-8"))
        else:
            data = raw.decode("utf-8")

        conn.close()
        return response.status, data

    def test_healthz(self):
        status, data = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")

    def test_readyz(self):
        status, data = self.request("GET", "/readyz")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ready")

    def test_list_orders(self):
        status, data = self.request("GET", "/api/v1/orders")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(data["orders"]), 2)

    def test_create_order_requires_token(self):
        status, data = self.request("POST", "/api/v1/orders", {"customer": "slava", "amount": 777})
        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "unauthorized")

    def test_create_order(self):
        status, data = self.request(
            "POST",
            "/api/v1/orders",
            {"customer": "slava", "amount": 777},
            {
                "Authorization": "Bearer dev-token",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(data["customer"], "slava")
        self.assertEqual(data["status"], "created")

    def test_metrics(self):
        status, data = self.request("GET", "/metrics")
        self.assertEqual(status, 200)
        self.assertIn("app_uptime_seconds", data)
        self.assertIn("app_requests_total", data)


if __name__ == "__main__":
    unittest.main()

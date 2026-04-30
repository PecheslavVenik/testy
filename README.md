# Platform Lab API

Small training API for Linux, Docker, k3s, Helm, CI, probes, secrets, and metrics practice.

The app has no external Python dependencies. It is intentionally boring so the interesting work happens in the operational layer around it.

## Local Run

```bash
python3 app/server.py
```

Useful endpoints:

```text
GET  /
GET  /healthz
GET  /readyz
GET  /metrics
GET  /-/config
GET  /api/v1/orders
GET  /api/v1/orders/1
POST /api/v1/orders
```

Create an order:

```bash
curl -X POST http://localhost:8080/api/v1/orders \
  -H "Authorization: Bearer dev-token" \
  -H "Content-Type: application/json" \
  -d '{"customer":"slava","amount":777}'
```

## Runtime Settings

```text
APP_NAME              default: platform-lab-api
APP_VERSION           default: 0.1.0
ENVIRONMENT           default: dev
PORT                  default: 8080
API_TOKEN             default: dev-token
FAIL_READY            default: false
READY_DELAY_SECONDS   default: 0
ERROR_RATE            default: 0
INSTANCE_ID           default: hostname
```

These variables are here for Kubernetes practice:

- `APP_NAME`, `APP_VERSION`, `ENVIRONMENT`, `ERROR_RATE`, `READY_DELAY_SECONDS` fit well into a ConfigMap.
- `API_TOKEN` fits into a Secret.
- `/healthz` is for liveness probes.
- `/readyz` is for readiness probes.
- `/metrics` is for Prometheus-style scraping.

## Tests

```bash
python3 -m unittest discover -s app -p "test_*.py"
```

# TMview Search API

Python service (AWS Lambda + API Gateway) that serves public trademark data from [TMview](https://www.tmdn.org/tmview/), fetched live on every request through a proxy.

## Endpoints

- `GET /search?q=<term>&page=<n>` returns `query`, `page`, `total_results`, `count`, `results[]`, `egress_ip`, `fetched_live_at` (`page` defaults to 1)
- `GET /health` returns `status`, `egress_ip` and `direct_ip_for_comparison` (the IP seen without the proxy, an extra field beyond the brief)

## Setup

```bash
pip install requests
cp .env.example .env    # then set values in your shell/env
python test_local.py
```

## Environment variables

| Variable | Purpose |
|---|---|
| `PROXY_URL` | Proxy as `http://USER:PASS@HOST:PORT` (required) |
| `TOTAL_KEY` | JSON key for the total count (default `totalResults`) |
| `PAGE_SIZE` | Rows per page (default `30`) |

## Deploy

1. `pip install --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 --target package requests`
2. Copy `handler.py` into `package/`, then zip the contents of `package/` as `deploy.zip`
3. Create a Python 3.12 Lambda, upload the zip, set handler to `handler.handler`, timeout 30s, add the env vars
4. Add an API Gateway HTTP API with route `ANY /{proxy+}` pointing to the function

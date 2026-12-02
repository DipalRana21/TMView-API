import json, os, time, random, datetime
import requests

TOTAL_KEY = os.environ.get("TOTAL_KEY", "totalResults")
TM_URL = "https://www.tmdn.org/tmview/api/search/results?translate=true"
DETAIL = "https://www.tmdn.org/tmdsview-cdc/trademark/data/{}"
IP_ECHO = "https://api.ipify.org?format=json"
PAGE_SIZE = int(os.environ.get("PAGE_SIZE", "30"))

HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Content-Type": "application/json; charset=utf-8",
    "Origin": "https://www.tmdn.org",
    "Referer": "https://www.tmdn.org/tmview/",
    "User-Agent": os.environ.get(
        "USER_AGENT",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"),
}
FIELDS = ["ST13", "markImageURI", "tmName", "tmOffice", "applicationNumber",
          "applicationDate", "tradeMarkStatus", "niceClass", "applicantName"]


class UpstreamError(Exception):
    pass


def pick_proxy():
    """Rotation: PROXY_LIST (comma-separated) -> random pick; else single
    PROXY_URL (a rotating gateway gives a new exit IP per connection)."""
    lst = [p.strip() for p in os.environ.get("PROXY_LIST", "").split(",") if p.strip()]
    url = random.choice(lst) if lst else os.environ.get("PROXY_URL")
    if not url:
        raise UpstreamError("No proxy configured (PROXY_URL / PROXY_LIST)")
    return {"http": url, "https": url}


def get_egress_ip(session):
    r = session.get(IP_ECHO, timeout=10)
    r.raise_for_status()
    return r.json()["ip"]


def call_tmview(session, q, page):
    body = {"page": str(page), "pageSize": str(PAGE_SIZE), "criteria": "C",
            "basicSearch": q, "newPage": True, "fields": FIELDS}
    last = None
    for attempt in range(3):                       # gentle retry with backoff
        try:
            r = session.post(TM_URL, headers=HEADERS, json=body, timeout=20)
            if r.status_code == 200 and "json" in r.headers.get("Content-Type", ""):
                return r.json()
            last = f"HTTP {r.status_code}, content-type {r.headers.get('Content-Type')}"
        except requests.RequestException as e:
            last = str(e)
        time.sleep(1.5 * (2 ** attempt))
    raise UpstreamError(f"TMview request failed: {last}")


def map_row(t):
    return {
        "name": t.get("tmName"),
        "office": t.get("tmOffice"),
        "status": t.get("tradeMarkStatus"),
        "application_number": t.get("applicationNumber"),
        "nice_classes": t.get("niceClass") or [],
        "applicant": "; ".join(t.get("applicantName") or []),
        "application_date": t.get("applicationDate"),
        "st13": t.get("ST13"),
        "source_url": DETAIL.format(t.get("ST13")),
    }


def resp(code, obj):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(obj)}


def handler(event, context):
    path = event.get("rawPath", "")
    qs = event.get("queryStringParameters") or {}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        s = requests.Session()           # fresh session per request
        s.proxies = pick_proxy()
        ip = get_egress_ip(s)
        if path.endswith("/health"):
            direct = requests.get(IP_ECHO, timeout=10).json()["ip"]   # no proxy
            return resp(200, {"status": "ok", "egress_ip": ip,
                              "direct_ip_for_comparison": direct})
        if path.endswith("/search"):
            q = (qs.get("q") or "").strip()
            if not q:
                return resp(400, {"error": "q is required"})
            try:
                page = max(1, int(qs.get("page", "1")))
            except ValueError:
                return resp(400, {"error": "page must be an integer"})
            data = call_tmview(s, q, page)
            rows = [map_row(t) for t in data.get("tradeMarks", [])]
            if TOTAL_KEY not in data:
                raise UpstreamError(f"total-count key '{TOTAL_KEY}' missing in TMview response")
            return resp(200, {"query": q, "page": page,
                              "total_results": data[TOTAL_KEY],
                              "count": len(rows), "results": rows,
                              "egress_ip": ip, "fetched_live_at": now})
        return resp(404, {"error": "not found"})
    except UpstreamError as e:
        return resp(502, {"error": str(e)})
"""
mitmproxy addon - captures every Swiggy API call from the app / web.
Usage:
    pip install mitmproxy
    mitmproxy -s swiggy_capture.py          # interactive (recommended)
    mitmdump -s swiggy_capture.py           # headless

Phone: Wi-Fi proxy -> <your-ip>:8080, install mitm cert (mitm.it).
Then open Swiggy app -> login -> browse -> add to cart -> place order.
Captured calls go to ./swiggy_api.log and ./swiggy_captured/*.json
"""
import json, os, re, time
from pathlib import Path
from mitmproxy import http

OUT = Path("swiggy_captured")
LOG = Path("swiggy_api.log")
HOSTS = ("swiggy.com", "swiggy.in", "swiggy.net")
SKIP = (".js", ".css", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".woff", ".woff2", ".ico", ".mp4", ".gif")
KEEP_BODY = ("menu", "cart", "order", "address", "otp", "user", "profile", "coupon",
             "checkout", "payment", "instamart", "collection", "category", "search", "item")

OUT.mkdir(exist_ok=True)


def _interesting(flow: http.HTTPFlow) -> bool:
    if not any(h in flow.request.pretty_host for h in HOSTS):
        return False
    return not flow.request.path.lower().split("?")[0].endswith(SKIP)


def response(flow: http.HTTPFlow) -> None:
    if not _interesting(flow):
        return

    path = flow.request.path
    status = flow.response.status_code if flow.response else 0
    line = f"[{time.strftime('%H:%M:%S')}] {flow.request.method} {status} {flow.request.pretty_url}"

    # headers + cookies that matter for replay
    auth_headers = {
        k: v for k, v in flow.request.headers.items()
        if k.lower() in ("authorization", "cookie", "deviceid", "usertoken", "x-device-id",
                         "user-agent", "content-type", "sid", "tid", "accept",
                         "matcher", "x-channel", "x-xid", "x-request-source")
    }
    with LOG.open("a", encoding="utf8") as f:
        f.write(line + "\n")
        if flow.request.content:
            body = flow.request.content[:4000]
            f.write("    req: " + repr(body) + "\n")
        f.write("    hdr: " + json.dumps(auth_headers)[:1000] + "\n")

    # dump body of the important ones
    if any(k in path.lower() for k in KEEP_BODY) and flow.response:
        ct = flow.response.headers.get("content-type", "")
        if "json" in ct:
            safe = re.sub(r"[^a-zA-Z0-9]+", "_", path.split("?")[0]).strip("_")[:80]
            name = f"{flow.request.method}_{safe}.json"
            try:
                data = flow.response.content.decode("utf8", "ignore")
                (OUT / name).write_text(data, encoding="utf8")
                # also keep a replayable descriptor
                desc = {
                    "method": flow.request.method,
                    "url": flow.request.pretty_url,
                    "headers": auth_headers,
                    "request_body": (flow.request.get_text() or "")[:5000],
                    "response_file": name,
                }
                (OUT / (name + ".req.json")).write_text(
                    json.dumps(desc, indent=2, ensure_ascii=False), encoding="utf8")
            except Exception as e:
                with LOG.open("a", encoding="utf8") as f:
                    f.write(f"    [dump error] {e}\n")


def done():
    with LOG.open("a", encoding="utf8") as f:
        f.write("\n--- capture session ended ---\n")
"""Private, loopback-only Bedrock adapter for the three CloudOps labs."""
import json
import math
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cloud_ops import aws_client

ROOT = Path(__file__).resolve().parent
PAGES = {"/index.html": "incident", "/kube.html": "pod", "/finops.html": "spend"}
FINDINGS = {"Readiness probe failure", "Memory pressure or OOM kill",
            "Container image fetch failure", "Pod cannot be scheduled",
            "Container repeatedly exits", "Volume binding or mount issue",
            "More evidence needed"}
FIELDS = {
    "incident": {"previous", "current", "priority"},
    "pod": {"finding"},
    "spend": {"days", "total_usd", "forecast_7d_usd", "spikes"},
}
SYSTEM = ("Act as a read-only CloudOps reviewer. Give a short assessment, uncertainty "
          "and two verification steps. Preserve incident priority. Window values are "
          "[invocations, errors, p95 milliseconds]. A pod finding is a classifier "
          "hypothesis only. Forecasts are estimates. Do not invent evidence, "
          "give executable commands or claim actions were taken.")


def valid_window(row):
    return (isinstance(row, list) and len(row) == 3
            and all(type(n) is int for n in row)
            and 0 <= row[1] <= row[0] <= 2000 and 0 <= row[2] <= 2500)


def prepare(data):
    if type(data) is not dict or type(data.get("lab")) is not str:
        raise ValueError
    lab = data["lab"]
    if lab not in FIELDS or set(data) != FIELDS[lab] | {"lab"}:
        raise ValueError
    if lab == "incident":
        valid = (valid_window(data["previous"]) and valid_window(data["current"])
                 and data["priority"] in ("VERIFY", "OBSERVE", "INVESTIGATE", "PAGE ADVISED"))
    elif lab == "pod":
        valid = type(data["finding"]) is str and data["finding"] in FINDINGS
    else:
        valid = (all(type(data[k]) is int for k in ("days", "spikes"))
                 and 14 <= data["days"] <= 366 and 0 <= data["spikes"] <= data["days"]
                 and all(type(n) in (int, float) and 0 <= n <= 1e15 and math.isfinite(n)
                         for n in (data["total_usd"], data["forecast_7d_usd"])))
    if not valid:
        raise ValueError
    return dict(system=[{"text": SYSTEM}], inferenceConfig={"maxTokens": 320},
                messages=[{"role": "user", "content": [{"text": json.dumps(data, allow_nan=False)}]}])


def model_id():
    model = os.getenv("OPS_CLAUDE_MODEL_ID", "")
    return model if (os.getenv("OPS_ENABLE_BEDROCK") == "1"
                     and "anthropic.claude" in model) else ""


class Session:
    def __init__(self, live=False):
        self.model = model_id() if live else ""
        self.remaining = 3 if self.model else 0
        self.lock = threading.Lock()

    def review(self, data, send):
        request = prepare(data)
        if not send:
            return dict(request=request, model=self.model, remaining=self.remaining)
        with self.lock:
            if not self.remaining:
                raise PermissionError
            self.remaining -= 1
        try:
            result = aws_client("bedrock-runtime").converse(modelId=self.model, **request)
            if result["stopReason"] != "end_turn":
                raise ValueError
            reply = " ".join(item.get("text", "") for item in
                             result["output"]["message"]["content"]).strip()
            if not reply:
                raise ValueError
            return dict(advice=reply[:3000], remaining=self.remaining)
        except Exception:
            raise RuntimeError("Advisory unavailable") from None


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value, mime="application/json"):
        raw = (value if isinstance(value, str) else json.dumps(value)).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                         "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = "/index.html" if self.path == "/" else self.path
        if self.headers.get("Host") != self.server.host or path not in PAGES:
            return self.reply(404, {})
        html = (ROOT / path[1:]).read_text(encoding="utf-8")
        panel = (ROOT / "review.html").read_text(encoding="utf-8")
        self.reply(200, html.replace("</body>", panel.replace("LAB_NAME", PAGES[path]) + "</body>"), "text/html")

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != "http://" + self.server.host
                or self.headers.get("Content-Type") != "application/json"
                or self.path not in ("/preview", "/review")):
            return self.reply(403, {})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            self.reply(200, self.server.session.review(data, self.path == "/review"))
        except (ValueError, RecursionError):
            self.reply(400, {"error": "Analyze a valid sample before reviewing."})
        except PermissionError:
            self.reply(403, {"error": "Live review is off or the session limit was reached."})
        except RuntimeError:
            self.reply(502, {"error": "Claude unavailable. Check AWS access and model configuration. Local results are unchanged."})


def server(port=8765, live=False):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.host = "127.0.0.1:" + str(httpd.server_port)
    httpd.session = Session(live)
    return httpd


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Allow up to three billable reviews")
    args = parser.parse_args()
    if args.live and not model_id():
        parser.error("Set OPS_ENABLE_BEDROCK=1 and OPS_CLAUDE_MODEL_ID to opt in.")
    with server(live=args.live) as app:
        print("http://" + app.host, "Live enabled" if app.session.model else "Free preview only", flush=True)
        app.serve_forever()

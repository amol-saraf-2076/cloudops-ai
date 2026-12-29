"""CloudOps triage. No credentials, cloud calls or model use by default."""
import argparse
import json
import math
import os
from datetime import datetime, timedelta, timezone
from typing import Literal

Scenario = Literal["healthy", "regression", "latency", "sparse", "cloudwatch"]
SAMPLES = {
    "healthy": [(500, 1, 250), (480, 1, 260)],
    "regression": [(500, 12, 500), (500, 24, 810)],
    "latency": [(250, 1, 310), (250, 2, 900)],
    "sparse": [(400, 10, 760), (20, 2, 930)],
}
GUIDES = {
    "quality": "Check request volume, ingestion lag and metric dimensions before escalation.",
    "errors": "Compare error rates across versions. Check downstream failures and throttles.",
    "duration": "Compare cold starts, concurrency and dependency timing against baseline.",
    "observe": "Review the next complete five-minute window and watch the error budget.",
}


def aws_client(service):
    import boto3
    from botocore.config import Config

    # Limit retries, especially when calls may incur inference charges.
    return boto3.client(service, config=Config(
        connect_timeout=4, read_timeout=25, retries={"total_max_attempts": 1}
    ))


def read_cloudwatch(now=None):
    """Two adjacent UTC buckets with a five-minute ingestion buffer."""
    function = os.getenv("OPS_LAMBDA_FUNCTION")
    if os.getenv("OPS_ENABLE_CLOUDWATCH") != "1" or not function:
        raise ValueError("Set OPS_ENABLE_CLOUDWATCH=1 and OPS_LAMBDA_FUNCTION locally.")
    now = now or datetime.now(timezone.utc)
    end = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0) - timedelta(minutes=5)
    times = [end - timedelta(minutes=m) for m in (10, 5)]
    specs = [("calls", "Invocations", "Sum"), ("errors", "Errors", "Sum"),
             ("duration", "Duration", "p95")]
    queries = [
        {"Id": key, "MetricStat": {"Metric": {
            "Namespace": "AWS/Lambda", "MetricName": name,
            "Dimensions": [{"Name": "FunctionName", "Value": function}],
        }, "Stat": stat, "Period": 300}}
        for key, name, stat in specs
    ]
    client = aws_client("cloudwatch")
    request = dict(StartTime=times[0], EndTime=end, MetricDataQueries=queries)
    seen_tokens = set()
    series = {}
    max_pages = 5
    raw_limit = os.getenv("OPS_CLOUDWATCH_MAX_PAGES", str(max_pages))
    try:
        max_pages = int(raw_limit)
    except ValueError:
        raise RuntimeError("OPS_CLOUDWATCH_MAX_PAGES must be a positive integer.") from None
    if max_pages < 1:
        raise RuntimeError("OPS_CLOUDWATCH_MAX_PAGES must be a positive integer.")
    try:
        for page_number in range(1, max_pages + 1):
            data = client.get_metric_data(**request)
            if not isinstance(data, dict):
                raise RuntimeError("CloudWatch returned an invalid response.")
            if data.get("Messages"):
                raise RuntimeError("CloudWatch returned metric messages. Check the configured query.")
            for row in data.get("MetricDataResults", []):
                if not isinstance(row, dict) or row.get("StatusCode") != "Complete":
                    continue
                metric_id = row.get("Id")
                timestamps = row.get("Timestamps", [])
                values = row.get("Values", [])
                if metric_id not in ("calls", "errors", "duration"):
                    continue
                if len(timestamps) != len(values):
                    raise RuntimeError("CloudWatch returned incomplete metric data.")
                for timestamp, value in zip(timestamps, values):
                    if not isinstance(timestamp, datetime) or type(value) not in (int, float):
                        raise RuntimeError("CloudWatch returned malformed metric data.")
                    if not math.isfinite(value) or value < 0:
                        raise RuntimeError("CloudWatch returned invalid metric values.")
                    series.setdefault(metric_id, {})[timestamp] = value
            next_token = data.get("NextToken")
            if not next_token:
                break
            if next_token in seen_tokens:
                raise RuntimeError("CloudWatch pagination repeated a continuation token.")
            seen_tokens.add(next_token)
            request["NextToken"] = next_token
        else:
            raise RuntimeError("CloudWatch pagination exceeded the safe page limit.")
    except RuntimeError:
        raise
    except Exception:
        raise RuntimeError("CloudWatch read failed. Check local AWS setup and permissions.") from None
    if not series:
        return [dict(start=t.isoformat(), **{k: None for k, _, _ in specs}) for t in times]
    if all(row_id in series for row_id in ("calls", "errors", "duration")):
        return [dict(start=t.isoformat(), **{k: series.get(k, {}).get(t) for k, _, _ in specs})
                for t in times]
    return [dict(start=t.isoformat(), **{k: series.get(k, {}).get(t) for k, _, _ in specs})
            for t in times]


def collect(scenario: Scenario):
    if scenario == "cloudwatch":
        return read_cloudwatch()
    if scenario not in SAMPLES:
        raise ValueError("Unknown scenario")
    return [dict(start=f"sample-{i}", calls=n, errors=e, duration=p)
            for i, (n, e, p) in enumerate(SAMPLES[scenario], 1)]


def finite_number(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def classify(row):
    if type(row) is not dict or any(key not in row for key in ("calls", "errors", "duration")):
        return {"signals": ["quality"], "error_pct": None}
    n, e, p = (row[key] for key in ("calls", "errors", "duration"))
    valid = all(finite_number(x) and x >= 0 for x in (n, e, p))
    if not valid or n < 100 or e > n or n % 1 or e % 1:
        return {"signals": ["quality"], "error_pct": None}
    flags = []
    error_pct = e / n * 100
    if error_pct >= 2:
        flags.append("errors")
    if p >= 750:
        flags.append("duration")
    return {"signals": flags, "error_pct": round(error_pct, 4)}


def triage(scenario: Scenario = "regression"):
    rows = []
    for row in collect(scenario):
        # Invalid values must not leak into JSON reports or model requests.
        clean = row | {
            key: row.get(key) if finite_number(row.get(key)) else None
            for key in ("calls", "errors", "duration")
        }
        rows.append(clean | classify(clean))
    previous, latest = (r["signals"] for r in rows)
    if "quality" in latest:
        priority = "verify telemetry"
    elif not latest:
        priority = "observe" if "quality" not in previous else "verify telemetry"
    elif previous and "quality" not in previous:
        priority = "page recommended"
    else:
        priority = "investigate"
    checks = list(latest)
    if "quality" in previous and "quality" not in checks:
        checks.append("quality")
    return {"source": scenario, "window_minutes": 5, "windows": rows, "priority": priority,
            "checks": [GUIDES[s] for s in checks or ["observe"]]}


def copilot(scenario: Scenario = "regression", use_claude: bool = False):
    """Bounded investigation. Decisions are deterministic, narrative is advisory."""
    report = triage(scenario)
    report["model_status"] = "off"
    if not use_claude:
        return report
    model = os.getenv("OPS_CLAUDE_MODEL_ID", "")
    if os.getenv("OPS_ENABLE_BEDROCK") != "1" or "anthropic.claude" not in model:
        raise ValueError("Enable OPS_ENABLE_BEDROCK=1 and configure OPS_CLAUDE_MODEL_ID locally.")
    try:
        client = aws_client("bedrock-runtime")
        history = [{"role": "user", "content": [{"text":
            "Draft a short incident handover from this JSON. Use the available tool if you "
            "need the escalation policy. " + json.dumps(report, allow_nan=False)}]}]
        request = dict(modelId=model, messages=history,
                       system=[{"text": "Preserve the priority. Distinguish evidence from "
                                        "hypotheses. No commands, actions or invented facts."}],
                       inferenceConfig={"maxTokens": 350})
        policy = {"toolSpec": {"name": "policy", "description": "Read local triage thresholds.",
                               "inputSchema": {"json": {"type": "object", "properties": {}}}}}
        result = client.converse(**request, toolConfig={"tools": [policy]})
        if result["stopReason"] == "tool_use":
            message = result["output"]["message"]
            calls = [c["toolUse"] for c in message["content"] if "toolUse" in c]
            if len(calls) != 1 or calls[0]["name"] != "policy" or calls[0]["input"] != {}:
                raise ValueError("Unsupported tool")
            history.extend([message, {"role": "user", "content": [{"toolResult": {
                "toolUseId": calls[0]["toolUseId"], "content": [{"text":
                    "At least 100 invocations per window. At least 2% errors or p95 "
                    "duration >= 750 ms triggers investigation. Two consecutive breaches "
                    "recommend paging. No notification is sent."}]}}]}])
            result = client.converse(**request, toolConfig={"tools": [policy]})
        if result["stopReason"] != "end_turn":
            raise ValueError("Incomplete response")
        text = " ".join(c.get("text", "") for c in result["output"]["message"]["content"]).strip()
        if not text:
            raise ValueError("Empty response")
        report.update(model_status="review required", advisory=text[:3000])
    except Exception:
        report["model_status"] = "unavailable; local checks retained"
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--scenario", choices=[*SAMPLES, "cloudwatch"], default="regression")
    cli.add_argument("--claude", action="store_true")
    args = cli.parse_args()
    try:
        result = copilot(args.scenario, args.claude)
    except (RuntimeError, ValueError) as exc:
        cli.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))

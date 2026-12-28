# CloudOps Copilot and MCP server

The Python tools run locally, independently of the public browser demos. They never deploy, send a page, execute shell commands or modify AWS resources. Start with a synthetic incident and connect only a personal sandbox if needed.

## Quick start

Use Python 3.11 or 3.12 from this directory. The offline CLI uses only the standard library.

```sh
python3 cloud_ops.py --scenario regression
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v test_cloud_ops
```

The regression sample moves from 2.4% to 4.8% errors. Two breached windows result in a paging recommendation. Try `healthy`, `latency` or `sparse` to compare outcomes. The test suite starts an actual MCP subprocess and uses simulated AWS responses.

## Connect an MCP host

Register a local standard-input/output server. Adjust paths to your checkout. The server waits for protocol messages when run directly.

```json
{
  "mcpServers": {
    "cloudops": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["/absolute/path/to/ops_server.py"]
    }
  }
}
```

| Tool | Sample arguments | Use |
| --- | --- | --- |
| inspect_windows | `{"scenario":"latency"}` | Inspect both windows and the rule behind a recommendation. |
| draft_handover | `{"scenario":"regression","use_claude":false}` | Return evidence and checks. Claude can add advisory prose when explicitly enabled. |
| rollout_check | `{"desired":2,"updated":1,"ready":2,"available":2}` | See why two available replicas can hide a stalled revision. Counts are supplied by the caller. |

## Optional AWS integrations

Use a local AWS profile with short-lived credentials and a configured region. Never paste credentials in the website, repository or tool arguments. Only enable the integrations needed. AWS API requests and inference can incur charges.

* For live collection, allow `cloudwatch:GetMetricData`, set `OPS_ENABLE_CLOUDWATCH=1` and supply `OPS_LAMBDA_FUNCTION` locally. Run `python cloud_ops.py --scenario cloudwatch`. The function name cannot be overridden by a tool caller. This application filter is not an IAM boundary.
* For a narrative, set `OPS_ENABLE_BEDROCK=1` and `OPS_CLAUDE_MODEL_ID` to an enabled Claude model ID supporting Converse and tools. Grant `bedrock:InvokeModel` for that model. Try `python cloud_ops.py --scenario regression --claude`. This sends synthetic metrics to Bedrock. Combining live metrics with Claude requires permission to share the aggregates.
* When using MCP, live calls are disabled unless `OPS_ENABLE_MCP_LIVE=1` is set separately and `OPS_MCP_LIVE_LIMIT` reserves a positive process-wide API-call budget. This limit reserves the worst-case CloudWatch page count plus Bedrock calls and is reset only when the MCP process restarts. Set `OPS_CLOUDWATCH_MAX_PAGES` to a positive integer (default 5) to bound paginated reads. MCP host approval and AWS quotas remain recommended. Pass only the relevant environment settings to the server process.

The collector reads two five-minute AWS/Lambda buckets with a five-minute buffer. It uses Invocations and Errors sums and Duration p95 in milliseconds. At least 100 invocations are required per window. An error rate of at least 2% or p95 of at least 750 ms triggers investigation. Missing or partial metrics never imply a zero. A recent healthy sample alone cannot confirm recovery.

The model receives the numeric report, timestamps, local recommendation and fixed checks. It can request one fixed policy lookup with no arguments. At most two Converse calls are allowed per handover. Unknown tools, multiple tool requests, truncation or model failures preserve the deterministic result without adding a generated advisory. Treat any advisory as untrusted text for human review.

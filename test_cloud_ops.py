"""Offline regression tests plus an MCP subprocess round trip."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from cloud_ops import copilot, triage, classify


@patch.dict(os.environ, {"OPS_ENABLE_CLOUDWATCH": "1", "OPS_LAMBDA_FUNCTION": "private-name",
                         "OPS_ENABLE_BEDROCK": "1", "OPS_CLAUDE_MODEL_ID": "anthropic.claude-test"})
class TriageTests(unittest.TestCase):
    def test_priority(self):
        for case, answer in [("healthy", "observe"), ("sparse", "verify telemetry"),
                             ("latency", "investigate"), ("regression", "page recommended")]:
            self.assertEqual(copilot(case)["priority"], answer)

    def test_thresholds(self):
        row = dict(calls=100, errors=2, duration=750)
        self.assertEqual(classify(row)["signals"], ["errors", "duration"])
        for bad in [{"calls": 99}, {"errors": None}, {"errors": 101}, {"duration": float("nan")}]:
            self.assertEqual(classify(row | bad)["signals"], ["quality"])

    def test_malformed_metrics_serialize_as_unavailable(self):
        row = dict(start="sample", calls=500, errors=1, duration=250)
        for invalid in (float("nan"), float("inf"), True, "250", 10**400):
            with self.subTest(invalid=type(invalid).__name__):
                bad = row | {"duration": invalid}
                self.assertEqual(classify(bad)["signals"], ["quality"])
                with patch("cloud_ops.collect", return_value=[row, bad]):
                    report = triage()
                    self.assertEqual(report["priority"], "verify telemetry")
                    self.assertIsNone(report["windows"][1]["duration"])
                    json.dumps(report, allow_nan=False)

        missing = {"start": "sample", "calls": 500, "errors": 1}
        self.assertEqual(classify(missing)["signals"], ["quality"])
        with patch("cloud_ops.collect", return_value=[row, missing]):
            self.assertIsNone(triage()["windows"][1]["duration"])

    def test_large_finite_metrics_keep_error_rate_bounded(self):
        row = dict(calls=1e308, errors=1e308, duration=250)
        self.assertEqual(classify(row), {"signals": ["errors"], "error_pct": 100.0})

    @patch.dict(os.environ, {}, clear=True)
    def test_closed_by_default(self):
        with self.assertRaises(ValueError):
            triage("cloudwatch")
        with self.assertRaises(ValueError):
            copilot(use_claude=True)

    @patch("cloud_ops.aws_client")
    def test_live_shape(self, client):
        call = client.return_value.get_metric_data
        def fake(**args):
            start = args["StartTime"]
            self.assertEqual(start.minute % 5, 0)
            self.assertEqual((args["EndTime"]-start).total_seconds(), 600)
            from datetime import timedelta
            return {"MetricDataResults": [{"Id": k, "Timestamps": [start + timedelta(minutes=5), start],
                      "Values": v, "StatusCode": "Complete"} for k,v in [
                          ("errors", [20, 1]), ("calls", [500, 500]), ("duration", [280, 290])]]}
        call.side_effect = fake
        report = triage("cloudwatch")
        self.assertEqual(report["priority"], "investigate")
        self.assertNotIn("private-name", str(report))
        call.side_effect = None
        call.return_value = {"NextToken": "partial"}
        self.assertEqual(triage("cloudwatch")["priority"], "verify telemetry")

    @patch("cloud_ops.aws_client")
    def test_policy_loop(self, client):
        query = client.return_value.converse
        tool = {"name":"policy", "input":{}, "toolUseId":"one"}
        turn = {"stopReason":"tool_use", "output":{"message":{"role":"assistant",
                "content":[{"toolUse":tool}]}}}
        query.side_effect = [turn, {"stopReason":"end_turn",
                                    "output":{"message":{"content":[{"text":"review"}]}}}]
        self.assertEqual(copilot(use_claude=True)["advisory"], "review")
        self.assertEqual(query.call_count, 2)
        query.reset_mock()
        query.side_effect = [turn, turn]
        self.assertNotIn("advisory", copilot(use_claude=True))
        self.assertEqual(query.call_count, 2)
        query.reset_mock()
        tool["name"] = "other"
        query.side_effect = [turn]
        self.assertNotIn("advisory", copilot(use_claude=True))
        self.assertEqual(query.call_count, 1)

    @patch("cloud_ops.aws_client")
    def test_model_outage(self, client):
        client.side_effect = RuntimeError("not available")
        answer = copilot(use_claude=True)
        self.assertEqual(answer["priority"], "page recommended")
        self.assertNotIn("advisory", answer)


class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        config = StdioServerParameters(command=sys.executable,
                                      args=[str(Path(__file__).with_name("ops_server.py"))])
        async with stdio_client(config) as streams:
            async with ClientSession(*streams) as s:
                await s.initialize()
                self.assertEqual(len((await s.list_tools()).tools), 3)
                result = await s.call_tool("draft_handover", {})
                self.assertEqual(result.structuredContent["priority"], "page recommended")
                result = await s.call_tool("rollout_check", dict(desired=2, ready=2, updated=1, available=2))
                self.assertEqual(result.structuredContent["revision_gap"], 1)
                invalid = await s.call_tool("inspect_windows", {"scenario":"invalid"})
                self.assertTrue(invalid.isError)

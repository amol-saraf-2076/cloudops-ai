import os
import unittest
from unittest.mock import patch
from advisory import Session, prepare

POD = {"lab": "pod", "finding": "Memory pressure or OOM kill"}


@patch.dict(os.environ, OPS_ENABLE_BEDROCK="1", OPS_CLAUDE_MODEL_ID="anthropic.claude-test")
class Tests(unittest.TestCase):
    @patch("advisory.aws_client")
    def test_preview_never_connects(self, client):
        session = Session()
        self.assertFalse(session.review(POD, False)["model"])
        with self.assertRaises(PermissionError):
            session.review(POD, True)
        client.assert_not_called()

    def test_reject_unexpected_fields_and_values(self):
        for value in (POD | {"log": "private"}, POD | {"finding": "raw log"},
                      dict(lab="spend", days=28, total_usd=float("nan"), forecast_7d_usd=4, spikes=1),
                      dict(lab="incident", previous=[3,4,0], current=[1,0,2], priority="VERIFY")):
            with self.assertRaises(ValueError):
                prepare(value)

    @patch("advisory.aws_client")
    def test_mocked_review(self, client):
        session = Session(True)
        request = session.review(POD, False)["request"]
        client.assert_not_called()
        invoke = client.return_value.converse
        invoke.return_value = {"stopReason":"end_turn", "output":{"message":{"content":[{"text":"Check limits."}]}}}
        self.assertEqual(session.review(POD, True)["advice"], "Check limits.")
        invoke.assert_called_once_with(modelId="anthropic.claude-test", **request)
        invoke.return_value = {"stopReason":"max_tokens"}
        with self.assertRaises(RuntimeError):
            session.review(POD, True)
        invoke.side_effect = Exception("private")
        with self.assertRaises(RuntimeError):
            session.review(POD, True)
        with self.assertRaises(PermissionError):
            session.review(POD, True)
        self.assertEqual(invoke.call_count, 3)

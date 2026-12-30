---
name: offline-incident-regression
description: Review or change CloudOps incident triage, telemetry validation, escalation thresholds, and advisory fallback with synthetic data and offline regression tests. Use when investigating incident-policy bugs or reviewing related pull requests.
---

# Offline incident regression

Read the repository instructions, README.md, BACKEND.md, cloud_ops.py and the relevant tests first. Inspect the current branch rather than assuming a specific revision. For browser triage, locate the current incident page and its tests.

1. Reproduce a concrete failure or identify a missing boundary case before changing code. Keep changes focused.
2. Use synthetic windows from the local scenarios or unittest mocks. Check the documented policy: fewer than 100 invocations is insufficient evidence; at least 2% errors or p95 duration of at least 750 ms is a breach. Verify adjacent boundaries and invalid, missing, or non-finite metrics. Check whether the latest window is healthy, breached, or unavailable before recommending escalation; do not describe an unverified root cause.
3. Preserve the deterministic priority on model errors, malformed replies, unknown tools and exhausted call limits. Mock AWS clients; do not enable live CloudWatch or Bedrock or use credentials. No deployments, network calls, paid services, or dependency installation.
4. Run `python3 -m unittest -v test_cloud_ops test_advisory` if dependencies are already available. For focused triage without optional dependencies, run `python3 -m unittest -v test_cloud_ops.TriageTests`. Review any browser regression commands in the current branch's instructions and use only existing offline checks.
5. Report the reproduction, minimal proposed change, tests actually run, results and blocked checks. If asked for review only, leave files unchanged. Never merge or deploy as part of running this skill.

A passing synthetic test demonstrates policy behavior, not production accuracy or AWS availability.

# Repository guidance for GitHub Copilot

- Inspect README, relevant source and tests before proposing changes. State assumptions and keep diffs narrowly scoped.
- Prefer existing patterns and standard-library utilities; explain any proposed new dependency.
- Use synthetic or redacted data. Never include credentials, access tokens, customer data, or employer infrastructure details.
- Default to offline, local validation. Never create AWS resources, deploy, run paid API/model calls, or change account settings without explicit maintainer approval.
- Add regression tests for changed behavior, run applicable checks, and report commands and actual results. Do not claim checks passed if they were not run.
- For pull request review, prioritize security, correctness, cost impact, backwards compatibility and reproducible evidence. Explain why each significant finding matters.

## Project context
- The browser incident, Kubernetes and FinOps labs are static and use local or synthetic inputs. Keep them usable without credentials or external inference.
- `cloud_ops.py` contains the local AWS incident workflow; `advisory.py` provides the offline Bedrock request preview, and `ops_server.py` exposes advisory MCP tools. Read BACKEND.md before changes to those interfaces.
- Preserve explicit opt-in for live services, loopback binding, redacted inputs and bounded attempts. Treat model output as advisory, not an infrastructure action.
- Run `python3 -m unittest -v test_cloud_ops test_advisory` offline. Confirm static pages still load independently.
- A useful first improvement is to audit malformed telemetry and non-finite numeric inputs, propose a narrowly scoped fix if a real issue exists, and add offline regression coverage.

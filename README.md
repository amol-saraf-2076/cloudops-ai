---
title: CloudOps AI
emoji: 📡
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
license: mit
short_description: Triage incidents, troubleshoot Kubernetes and model cloud spend
---

# CloudOps AI

[Offline Bedrock preview](#preview-a-claude-review-for-any-lab) shows the request locally without calling a model.

[Run the incident lab](https://amol-saraf-2076.github.io/copilot.html) · [Diagnose a pod](https://amol-saraf-2076.github.io/kube.html) · [Review cloud spend](https://amol-saraf-2076.github.io/finops.html) · [MCP and AWS setup](https://github.com/amol-saraf-2076/cloudops-ai/blob/main/BACKEND.md)

Three independent browser tools and a local Python copilot for practicing cloud operations. No cloud account is required for the interactive labs.

| Lab | Try this | Method |
| --- | --- | --- |
| Incident copilot | Start with a latency spike, advance one window, then download the handover. | A deterministic escalation policy and a three-neighbor comparison of error rate and p95 latency. |
| Kubernetes | Compare the readiness and image pull examples. Check the evidence before using the suggested diagnostics. | A small local text classifier ranks example patterns and can abstain. |
| FinOps | Load the 42-day sample, adjust the cost assumptions and export the forecast. | Trend projection with robust spike detection across AWS, Azure and GCP. |

The browser apps use synthetic examples or local inputs. Use only redacted events and anonymized data. The classifiers are teaching examples with no measured production accuracy. No browser action changes infrastructure or calls a paid API.

## Run locally

From this directory, run `python3 -m http.server 8000 --bind 127.0.0.1` and open http://127.0.0.1:8000. The three HTML pages contain their own assets. For a static Hugging Face Space use this README and the HTML files.

## Preview a Claude review for any lab

Run `python3 advisory.py` from this repository with Python 3.10+ and open [the private lab](http://127.0.0.1:8765/). Choose a lab, adjust a sample, then select **Preview request** at the bottom. This mode needs no AWS account, packages or network connection beyond localhost. It shows the exact Converse request body and does not generate a model reply.

| Lab | Information included in the preview |
| --- | --- |
| Incident | Two metric windows and the current priority |
| Kubernetes | One predefined classifier finding, excluding pod identifiers and logs |
| FinOps | Period length, aggregate USD spend, seven-day forecast and spike count |

The public Space and GitHub Pages stay static. The review panel runs only on your machine. Keep the server on loopback without port forwarding or a public proxy. Stop with Ctrl+C.

### Optional paid mode

Only after choosing to incur AWS charges, install the dependencies and follow the Bedrock settings in [BACKEND.md](BACKEND.md) with a personal AWS profile and access to the configured Claude model. Start `python3 advisory.py --live`. Both the live flag and the environment settings are required. Previewing still makes no model call. A separate send button submits the reviewed snapshot once. Each server process allows three attempts including failures. Restarting resets the count. This is not a monetary cap. No CloudWatch permissions are needed for browser reviews.

Run `python3 -m unittest test_advisory` for offline validation and mocked inference tests.

## CloudWatch, Claude and MCP

The separate Python implementation reads synthetic Lambda windows by default. Run `python3 cloud_ops.py --scenario regression`. The optional agent can consult a bounded policy tool through Claude on Amazon Bedrock. CloudWatch and model calls require explicit local configuration, have costs and are disabled by default. The stdio MCP server exposes three advisory tools for use in a local client. Never put AWS credentials in static files.

See [the backend guide](https://github.com/amol-saraf-2076/cloudops-ai/blob/main/BACKEND.md) for permissions, environment settings, failure handling and tests.

## Related infrastructure

[Grafana dashboard 26297](https://grafana.com/grafana/dashboards/26297/) — Kubernetes rollout health

[Helm chart](https://artifacthub.io/packages/helm/saraf-cloudops/cloudops) for the separate CloudOps dashboard · [Grafana rollout template JSON](https://amol-saraf-2076.github.io/cloudops-rollout.json) · [AWS Builder Center](https://builder.aws.com/community/@amolsaraf2076)

MIT · Amol Saraf

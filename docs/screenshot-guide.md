# Screenshot guide

Save each file in `docs/evidence/`. Menu names may differ slightly.
In terminal screenshots, show the command and its output together. Hide your AWS account ID
(also inside ARNs) and your email address.

| Order | File | Where | Must show |
|---|---|---|---|
| 1 | `02-local-gate.png` | Terminal: `python scripts/local_gate_demo.py`, or GitHub > Actions > CI > last step | Good model passed, weak model refused with reasons |
| 2 | `01-pipeline.png` | SageMaker Studio > Pipelines > `complaint-triage-training` > latest run, or the log of GitHub > Actions > *Train and register model* | Every step succeeded |
| 3 | `03-cloud-gate.png` (optional) | Same place, run with `train_fraction` 0.01 | Stopped at `GateFailed` |
| 4 | `04-registry.png` | CloudShell: `release.py list` before and after `approve` | Pending, then Approved |
| 5 | `05-deploy.png` | GitHub > Actions > *Deploy approved model* | Green run, separate from training |
| 6 | `07-verified.png` | End of that run's log | `VERIFIED live=...` |
| 7 | `06-auth.png` | CloudShell: `normal.json` with `--unsigned`, then signed | 403, then 201 |
| 8 | `08-summary.png` | CloudShell: `normal.json` | `aiSummary` filled in, `ROUTED` |
| 9 | `10-pii.png` | CloudShell: `sensitive.json` | `maskedMessage` and `piiMasked` |
| 10 | `12-bedrock-down.png` | CloudShell: `bedrock_down` mode | Team kept, no summary, `MANUAL_REVIEW` |
| 11 | `09-invalid.png` | CloudShell: `invalid_output` mode | `INVALID_MODEL_OUTPUT` |
| 12 | `11-unsafe.png` | CloudShell: `unsafe_output` mode | `UNSAFE_OUTPUT_ASKS_FOR_SECRET` |
| 13 | `11b-guardrail.png` | Bedrock > Guardrails > `complaint-triage-app-guardrail` | Filters and personal data rules |
| Last | `13-cleanup.png` | CloudShell: end of `cleanup.sh` | No endpoints or stacks left |

The three failure modes are simulated. Say so in the evidence and in the video.
Afterwards, replace each "Pending" in `evidence/README.md` with a link to its file.

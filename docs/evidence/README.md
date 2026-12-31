# Evidence

Save each screenshot in this folder under the name shown, then change Pending to a link.
Hide your AWS account ID and email address before committing, because this repository is public.

| Criterion | What to capture | File | Status |
|---|---|---|---|
| Automated pipeline (10) | SageMaker pipeline graph, all steps green | `01-pipeline.png` | Pending |
| Gate and failure test (10) | Output of `local_gate_demo.py` | `02-local-gate.png` | Pending |
| | Optional: cloud run with `train_fraction` 0.01 stopping at the gate | `03-cloud-gate.png` | Pending |
| Registry and approval (10) | Versions list, and the approval note | `04-registry.png` | Pending |
| Separate deployment (10) | Successful *Deploy approved model* run | `05-deploy.png` | Pending |
| Authenticated inference (7) | Signed 201 and unsigned 403 | `06-auth.png` | Pending |
| | `VERIFIED live=...` line | `07-verified.png` | Pending |
| Rollback (3) | Decision note; rollback tests in `tests/test_release.py` | - | In repository |
| Foundation model (10) | Response containing `aiSummary` | `08-summary.png` | Pending |
| Output validation (8) | `invalid_output` run goes to review | `09-invalid.png` | Pending |
| PII protection (8) | `sensitive.json` response with masked text | `10-pii.png` | Pending |
| Output safety (8) | `unsafe_output` run withheld; guardrail settings | `11-unsafe.png`, `11b-guardrail.png` | Pending |
| Dependency failure (6) | `bedrock_down` run keeps routing | `12-bedrock-down.png` | Pending |
| Cleanup | End of `cleanup.sh` | `13-cleanup.png` | Pending |

Demonstration video: _add link_

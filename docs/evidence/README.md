# Evidence

The AWS account number is hidden in every screenshot. The three failure modes marked *simulated*
are switched on by an operator; the prompt-attack block is a real guardrail decision.

| Criterion | What it shows | Evidence |
|---|---|---|
| Automated pipeline (10) | Every SageMaker pipeline step succeeded | [01](01-pipeline.png) |
| Gate and failure test (10) | Good model passes, weak model is refused, with reasons | [02](02-local-gate.png) |
| Registry and approval (10) | Version 1 pending, with its scores | [04](04-registry.png) |
| | Approval with a note, then status Approved | [04b](04b-approved.png) |
| Separate deployment (10) | Reviewer approval in the deployment workflow | [05b](05b-approval.png) |
| | Deployment workflow succeeded | [05](05-deploy.png) |
| Authenticated inference (7) | Unsigned call gets 403, signed call gets 201 | Pending: `06-auth.png` |
| | `VERIFIED live=...` proves that the approved version is live | [05](05-deploy.png) |
| Rollback (3) | Procedure and tests | [Decision note](../decision-note.md), [tests](../../tests/test_release.py) |
| Foundation model (10) | Team, confidence and generated summary | [08](08-summary.png) |
| Output validation (8) | Invalid output goes to review (simulated) | Pending: `09-invalid.png` |
| PII protection (8) | Name, NIC, phone, email and card are masked | [10](10-pii.png) |
| Output safety (8) | Request for a PIN is withheld (simulated) | Pending: `11-unsafe.png` |
| | Guardrail settings | Pending: `11b-guardrail.png` |
| | Real prompt attack blocked by the guardrail | [11c](11c-injection.png) |
| Dependency failure (6) | Routing survives when Bedrock is down (simulated) | Pending: `12-bedrock-down.png` |
| Cleanup | Nothing left running | Pending: `13-cleanup.png` |

Demonstration video: _add link_

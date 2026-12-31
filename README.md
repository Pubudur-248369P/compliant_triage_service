# Complaint triage for a retail bank

A customer complaint comes in. A custom ML model picks the team that should handle it, and a
managed foundation model writes a short summary and handover note. If anything is unsafe,
uncertain or unavailable, a person reviews it.

MSc in Data Science and AI, University of Moratuwa - Applied AI assessment.
Runs on AWS in one region, ap-south-1 (Mumbai). All personal details in this repository are fabricated.

- [Technical decision note](docs/decision-note.md) ([PDF](docs/decision-note.pdf))
- [Evidence](docs/evidence/README.md)
- [Step-by-step run guide](docs/run-guide.md), [screenshot guide](docs/screenshot-guide.md) and
  [demo script](docs/demo-script.md)

## Architecture

```mermaid
flowchart TB
  subgraph Train["Train - GitHub Actions starts a SageMaker pipeline"]
    direction LR
    D[Banking77 data] --> P[Prepare] --> T[Train] --> E[Evaluate] --> G{Release gate}
    G -->|fail| X[Stop: not registered]
    G -->|pass| R[(Model Registry: pending approval)]
  end
  subgraph Release["Release - GitHub Actions: deploy-model.yml"]
    direction LR
    V[Deploy approved version, then verify] --> S[SageMaker serverless endpoint]
  end
  R --> H[Person approves] --> V
  C[Bank system] -->|SigV4-signed request| A[API Gateway] --> M
  subgraph Triage["Triage Lambda"]
    direction LR
    M[Mask personal data] --> K[Classify] --> F[Summarise] --> O[Validate output]
  end
  K <--> S
  F <-->|Guardrail on input and output| B[Amazon Bedrock]
  O --> DB[(DynamoDB: masked record)]
  O -->|unsafe, uncertain or failed| Q[Manual review queue]
```

[Diagram as an image](docs/architecture.png)

## What is in the repository

| Path | Contents |
|---|---|
| `ml/src` | Prepare, train, serve, evaluate and gate |
| `ml/config/release_criteria.json` | Version-controlled release limits |
| `ml/pipeline.py` | SageMaker pipeline definition |
| `ml/deploy/release.py` | Approve, deploy, verify and roll back |
| `app/` | API, masking, Bedrock adapter and guardrail |
| `infra/bootstrap.yaml` | Storage, model group, roles and budget alert |
| `.github/workflows` | Tests; training; model deployment (three separate workflows) |
| `events/` | Synthetic complaints |

## Run it without AWS

Python 3.12:

```bash
pip install -r requirements-dev.txt
pytest -q
python scripts/local_gate_demo.py   # good model passes, weak model is refused
```

To run it on AWS, follow the [run guide](docs/run-guide.md). To remove everything, run
`scripts/cleanup.sh`.

## Reused code and own work

| Reused or adapted ([details](NOTICE.md)) | New in this project |
|---|---|
| Parsing and validating model JSON | Entire ML pipeline, gate, registry and release tool |
| Bedrock Converse request with guardrail | Three GitHub Actions workflows without stored keys |
| Guardrail resource, extended here | Local masking, including Sri Lankan NIC and phone formats |
| Structured logging, failure switches | Output safety policy, time budget, manual review queue |
| | Signed API access, least-privilege roles, tests |

## Known limits

- Banking77 holds short English queries, not full complaints. The 77-to-6 team mapping is ours.
- Name and address masking uses patterns, so it can miss some. The Bedrock guardrail is the
  second check.
- The first request after a quiet period is slow, because the endpoint scales to zero. If it
  takes too long, the complaint goes to manual review.

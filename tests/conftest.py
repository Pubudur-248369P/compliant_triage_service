import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
for folder in ("app/src/triage", "ml/src", "ml/src/training", "ml/deploy", "ml"):
    sys.path.insert(0, str(ROOT / folder))
os.environ.update(AWS_DEFAULT_REGION="us-east-1", AWS_ACCESS_KEY_ID="testing",
                  AWS_SECRET_ACCESS_KEY="testing", BEDROCK_MODEL_ID="m", GUARDRAIL_ID="g",
                  GUARDRAIL_VERSION="1", ENDPOINT_NAME="e", TABLE_NAME="t",
                  REVIEW_QUEUE_URL="https://queue.example")

"""POST /complaints: mask -> classify -> summarise -> store -> route or send to review."""
import base64
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

import pii
import summary

TEAMS = {"fraud_security", "card_services", "transfers_topups", "cash_atm", "fees_refunds",
         "accounts_identity"}
MIN_CONFIDENCE = 0.5
MAX_MESSAGE = 2000
_clients = {}


def aws(name):
    if name not in _clients:
        if name == "sagemaker-runtime":  # allows for a serverless cold start
            config = Config(connect_timeout=1, read_timeout=13, retries={"total_max_attempts": 1})
        else:
            config = Config(connect_timeout=1, read_timeout=2, retries={"total_max_attempts": 2})
        _clients[name] = boto3.client(name, config=config)
    return _clients[name]


def log(message, **fields):
    print(json.dumps({"message": message, **fields}))


def reply(status, body):
    return {"statusCode": status, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body)}


def read_request(event):
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body, validate=True).decode("utf-8")
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("Body must be a JSON object")
    message, name = data.get("message"), data.get("customerName", "")
    if not isinstance(message, str) or not 10 <= len(message.strip()) <= MAX_MESSAGE:
        raise ValueError(f"'message' must be 10 to {MAX_MESSAGE} characters")
    if not isinstance(name, str) or len(name) > 100:
        raise ValueError("'customerName' must be text of at most 100 characters")
    return message.strip(), name.strip()


def classify(text):
    if os.environ.get("FAILURE_MODE") == "classifier_down":
        raise ClientError({"Error": {"Code": "ServiceUnavailable"}}, "InvokeEndpoint")
    response = aws("sagemaker-runtime").invoke_endpoint(
        EndpointName=os.environ["ENDPOINT_NAME"], ContentType="application/json",
        Body=json.dumps({"text": text}))
    result = json.loads(response["Body"].read())
    if result["team"] not in TEAMS or not 0 <= result["confidence"] <= 1:
        raise ValueError("unexpected classifier output")
    return result


def save(record):
    item = {k: v for k, v in record.items() if v is not None}
    encode = TypeSerializer().serialize
    item = json.loads(json.dumps(item), parse_float=Decimal)
    item["expiresAt"] = int((datetime.now(timezone.utc) + timedelta(days=7)).timestamp())
    aws("dynamodb").put_item(TableName=os.environ["TABLE_NAME"],
                             Item={k: encode(v) for k, v in item.items()})


def lambda_handler(event, context):
    try:
        message, name = read_request(event)
    except ValueError as error:  # includes JSON and base64 errors
        detail = str(error) if type(error) is ValueError else "Body is not valid JSON"
        return reply(400, {"error": detail})

    complaint_id = f"cmp-{uuid.uuid4()}"
    masked, kinds = pii.mask(message, [name] if name else [])
    review = []

    team, confidence = None, None
    try:
        result = classify(masked)
        team, confidence = result["team"], result["confidence"]
        if confidence < MIN_CONFIDENCE:
            review.append("LOW_CONFIDENCE")
    except (ClientError, BotoCoreError, ValueError, KeyError, TypeError) as error:
        log("Classifier failed", complaintId=complaint_id, errorType=type(error).__name__)
        review.append("CLASSIFIER_UNAVAILABLE")

    generated = None
    try:
        generated = summary.summarise(masked, context.get_remaining_time_in_millis)
    except summary.SummaryUnavailable as error:
        review.append(error.reason)

    record = {
        "complaintId": complaint_id,
        "receivedAt": datetime.now(timezone.utc).isoformat(),
        "status": "MANUAL_REVIEW" if review else "ROUTED",
        "reviewReasons": review,
        "team": team,
        "confidence": confidence,
        "aiSummary": generated,
        "maskedMessage": masked,
        "piiMasked": kinds,
    }
    try:
        save(record)
        if review:
            aws("sqs").send_message(
                QueueUrl=os.environ["REVIEW_QUEUE_URL"],
                MessageBody=json.dumps({"complaintId": complaint_id, "reasons": review}))
    except (ClientError, BotoCoreError) as error:
        log("Could not store complaint", complaintId=complaint_id,
            errorType=type(error).__name__)
        return reply(503, {"error": "Complaint was not accepted. Please try again."})

    log("Complaint processed", complaintId=complaint_id, status=record["status"], team=team,
        reviewReasons=review, piiMasked=kinds)
    return reply(201, record)

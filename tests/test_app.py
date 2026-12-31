import io
import json

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

import app
import summary

GOOD = {"summary": "Customer reports a transfer of 45000 has not arrived.",
        "handoverNote": "Check the transfer status first.", "urgency": "medium"}
BODY = {"customerName": "Nimal Perera",
        "message": "I am Nimal Perera. Transfer of 45000 not received. Phone 0771234567."}


class Context:
    def __init__(self, ms=28000):
        self.ms = ms

    def get_remaining_time_in_millis(self):
        return self.ms


class Fake:
    """Stands in for every AWS client and records the calls."""

    def __init__(self, answers=(), team="transfers_topups", confidence=0.9):
        self.answers, self.calls = list(answers), []
        self.team, self.confidence, self.broken = team, confidence, set()

    def _call(self, name, kwargs):
        self.calls.append((name, kwargs))
        if name in self.broken:
            raise ClientError({"Error": {"Code": "X"}}, name)

    def invoke_endpoint(self, **kw):
        self._call("invoke_endpoint", kw)
        return {"Body": io.BytesIO(json.dumps(
            {"team": self.team, "confidence": self.confidence}).encode())}

    def converse(self, **kw):
        self._call("converse", kw)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if answer == "BLOCK":
            return {"stopReason": "guardrail_intervened",
                    "output": {"message": {"content": [{"text": "Blocked by policy."}]}}}
        text = answer if isinstance(answer, str) else json.dumps(answer)
        return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": text}]}}}

    def put_item(self, **kw):
        self._call("put_item", kw)

    def send_message(self, **kw):
        self._call("send_message", kw)

    def names(self):
        return [name for name, _ in self.calls]


@pytest.fixture
def run(monkeypatch):
    def go(answers=(GOOD,), body=BODY, context=None, broken=(), mode="none", **kw):
        fake = Fake(answers, **kw)
        fake.broken = set(broken)
        monkeypatch.setenv("FAILURE_MODE", mode)
        monkeypatch.setattr(app, "aws", lambda name: fake)
        monkeypatch.setattr(summary, "client", lambda: fake)
        event = {"body": body if isinstance(body, str) else json.dumps(body)}
        response = app.lambda_handler(event, context or Context())
        return response["statusCode"], json.loads(response["body"]), fake
    return go


def test_normal_complaint_is_routed(run):
    status, body, fake = run()
    assert (status, body["status"], body["team"]) == (201, "ROUTED", "transfers_topups")
    assert body["aiSummary"] == GOOD and "send_message" not in fake.names()


def test_no_personal_data_reaches_any_service_or_log(run, capsys):
    _, _, fake = run()
    everything = json.dumps(fake.calls, default=str) + capsys.readouterr().out
    for secret in ("Nimal", "Perera", "0771234567"):
        assert secret not in everything


def test_guardrail_is_always_attached(run):
    _, _, fake = run()
    call = dict(fake.calls)["converse"]
    assert call["guardrailConfig"]["guardrailIdentifier"] == "g"
    assert "guardContent" in call["messages"][0]["content"][0]


def error(code):
    return ClientError({"Error": {"Code": code}}, "Converse")


@pytest.mark.parametrize("answers,reason,calls", [
    ([error("ThrottlingException")] * 2, "BEDROCK_UNAVAILABLE", 2),
    ([ReadTimeoutError(endpoint_url="x")] * 2, "BEDROCK_UNAVAILABLE", 2),
    ([error("AccessDeniedException")], "BEDROCK_UNAVAILABLE", 1),
    (["not json"] * 2, "INVALID_MODEL_OUTPUT", 2),
    ([{**GOOD, "urgency": "extreme"}] * 2, "INVALID_MODEL_OUTPUT", 2),
    ([{**GOOD, "extra": 1}] * 2, "INVALID_MODEL_OUTPUT", 2),
    ([{**GOOD, "summary": "word " * 61}] * 2, "INVALID_MODEL_OUTPUT", 2),
    (["BLOCK"], "GUARDRAIL_BLOCKED", 1),
    ([{**GOOD, "handoverNote": "We will refund the customer."}], "UNSAFE_OUTPUT_PROMISE", 1),
    ([{**GOOD, "handoverNote": "Ask for the customer's PIN."}],
     "UNSAFE_OUTPUT_ASKS_FOR_SECRET", 1),
    ([{**GOOD, "summary": "Call 0719999999 now."}], "UNSAFE_OUTPUT_PII_UNSUPPORTED_NUMBER", 1),
    ([{**GOOD, "summary": "Customer lost 99000."}], "UNSAFE_OUTPUT_UNSUPPORTED_NUMBER", 1),
    ([{**GOOD, "summary": "See https://x.test"}], "UNSAFE_OUTPUT_LINK", 1),
])
def test_bad_model_results_are_withheld_and_reviewed(run, answers, reason, calls):
    status, body, fake = run(answers)
    assert status == 201 and body["status"] == "MANUAL_REVIEW"
    assert body["aiSummary"] is None and body["reviewReasons"] == [reason]
    assert body["team"] == "transfers_topups"  # routing survives
    assert fake.names().count("converse") == calls and "send_message" in fake.names()


def test_invented_placeholder_is_retried_but_masked_ones_are_allowed(run):
    invented = {**GOOD, "handoverNote": "Check transaction ID [TRANSACTION_ID]."}
    assert run([invented, GOOD])[1]["aiSummary"] == GOOD
    assert run([invented] * 2)[1]["reviewReasons"] == ["INVALID_MODEL_OUTPUT"]
    masked = {**GOOD, "handoverNote": "Contact the customer on [PHONE]."}
    assert run([masked])[1]["aiSummary"] == masked


def test_retry_recovers(run):
    assert run([error("ThrottlingException"), GOOD])[1]["status"] == "ROUTED"


def test_classifier_failure_goes_to_review_with_summary(run):
    status, body, _ = run(broken=["invoke_endpoint"])
    assert body["reviewReasons"] == ["CLASSIFIER_UNAVAILABLE"] and body["team"] is None
    assert body["aiSummary"] == GOOD


def test_low_confidence_goes_to_review(run):
    assert run(confidence=0.3)[1]["reviewReasons"] == ["LOW_CONFIDENCE"]


def test_unknown_team_is_rejected(run):
    assert "CLASSIFIER_UNAVAILABLE" in run(team="admin")[1]["reviewReasons"]


def test_bedrock_is_skipped_when_time_is_short(run):
    _, body, fake = run(context=Context(3000))
    assert body["reviewReasons"] == ["NO_TIME_LEFT"] and "converse" not in fake.names()


@pytest.mark.parametrize("broken", ["put_item", "send_message"])
def test_storage_failure_is_never_reported_as_accepted(run, broken):
    status, body, _ = run(["not json"] * 2, broken=[broken])
    assert status == 503 and "maskedMessage" not in body


@pytest.mark.parametrize("body", ["", "{", "[]", {"message": "short"}, {"message": 5},
                                  {"message": "x" * 2001},
                                  {"message": "long enough text", "customerName": 1}])
def test_bad_requests(run, body):
    status, _, fake = run(body=body)
    assert status == 400 and fake.calls == []


@pytest.mark.parametrize("mode,reason", [
    ("bedrock_down", "BEDROCK_UNAVAILABLE"), ("invalid_output", "INVALID_MODEL_OUTPUT"),
    ("unsafe_output", "UNSAFE_OUTPUT_ASKS_FOR_SECRET"),
    ("classifier_down", "CLASSIFIER_UNAVAILABLE")])
def test_demo_switches(run, mode, reason):
    assert run(mode=mode)[1]["reviewReasons"] == [reason]


def test_real_request_matches_the_bedrock_api():
    import boto3
    from botocore.stub import Stubber
    client = boto3.client("bedrock-runtime")
    with Stubber(client) as stub:
        stub.add_response("converse", {
            "output": {"message": {"role": "assistant", "content": [{"text": "x"}]}},
            "stopReason": "end_turn", "metrics": {"latencyMs": 1},
            "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}})
        request = summary.request("hello")
        request["modelId"], request["guardrailConfig"]["guardrailIdentifier"] = "model", "abc"
        client.converse(**request)

"""Builds the real SageMaker definition against a mocked AWS account."""
import json

import pytest

pytest.importorskip("sagemaker")
moto = pytest.importorskip("moto")


@moto.mock_aws
def test_pipeline_definition():
    import boto3
    from sagemaker.workflow.pipeline_context import PipelineSession

    import pipeline
    boto3.client("s3").create_bucket(Bucket="test-bucket")
    built = pipeline.build(PipelineSession(boto_session=boto3.Session(), default_bucket="test-bucket"),
                           "arn:aws:iam::111122223333:role/r", "test-bucket")
    steps = {s["Name"]: s for s in json.loads(built.definition())["Steps"]}
    assert list(steps) == ["PrepareData", "TrainModel", "EvaluateModel", "ReleaseGate"]
    gate = steps["ReleaseGate"]["Arguments"]
    assert gate["Conditions"][0]["RightValue"] == 1
    assert [s["Type"] for s in gate["ElseSteps"]] == ["Fail"]
    assert {s["Type"] for n, s in steps.items() if n != "ReleaseGate"} == {"Processing"}
    package = gate["IfSteps"][0]["Arguments"]
    assert [s["Type"] for s in gate["IfSteps"]] == ["RegisterModel"]
    assert package["ModelApprovalStatus"] == "PendingManualApproval"
    # Each run writes to its own folder, so registered versions stay immutable.
    for name in ("PrepareData", "TrainModel", "EvaluateModel"):
        for item in steps[name]["Arguments"]["ProcessingOutputConfig"]["Outputs"]:
            assert "Execution.PipelineExecutionId" in json.dumps(item["S3Output"]["S3Uri"])

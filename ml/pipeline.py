"""Define, upload and run the SageMaker training pipeline.

prepare -> train -> evaluate -> gate -> register (PendingManualApproval) or fail

Training runs as a processing job, because new accounts have quota for those but not for
training jobs, and this small CPU model needs nothing more.
"""
import argparse
import os
import pathlib
import sys
import time

import boto3
from sagemaker import image_uris
from sagemaker.model import Model
from sagemaker.model_metrics import MetricsSource, ModelMetrics
from sagemaker.processing import ProcessingInput, ProcessingOutput
from sagemaker.sklearn.processing import SKLearnProcessor
from sagemaker.workflow.condition_step import ConditionStep
from sagemaker.workflow.conditions import ConditionEquals
from sagemaker.workflow.execution_variables import ExecutionVariables
from sagemaker.workflow.fail_step import FailStep
from sagemaker.workflow.functions import Join, JsonGet
from sagemaker.workflow.model_step import ModelStep
from sagemaker.workflow.parameters import ParameterFloat, ParameterString
from sagemaker.workflow.pipeline import Pipeline
from sagemaker.workflow.pipeline_context import PipelineSession
from sagemaker.workflow.properties import PropertyFile
from sagemaker.workflow.steps import ProcessingStep

ROOT = pathlib.Path(__file__).resolve().parent
PIPELINE_NAME = "complaint-triage-training"
MODEL_GROUP = "complaint-triage-classifier"
SKLEARN_VERSION = "1.2-1"


def build(session, role, bucket):
    processing_instance = ParameterString("ProcessingInstanceType", "ml.t3.medium")
    train_fraction = ParameterFloat("TrainFraction", 1.0)
    source_commit = ParameterString("SourceCommit", "local")

    def output(name, folder):
        # One folder per run: a later run can never overwrite a registered model.
        return ProcessingOutput(output_name=name, source=folder, destination=Join(on="/", values=[
            f"s3://{bucket}/complaint-triage/runs", ExecutionVariables.PIPELINE_EXECUTION_ID,
            name]))

    upload = lambda local, name: session.upload_data(  # noqa: E731
        str(local), bucket=bucket, key_prefix=f"complaint-triage/{name}")
    raw_uri = upload(ROOT / "data/raw", "raw")
    config_uri = upload(ROOT / "config", "config")
    serving_uri = upload(ROOT / "src/training/inference.py", "serving")

    processor = SKLearnProcessor(
        framework_version=SKLEARN_VERSION, role=role, instance_type=processing_instance,
        instance_count=1, volume_size_in_gb=10, max_runtime_in_seconds=900,
        base_job_name="complaint-triage", sagemaker_session=session,
    )
    base = "/opt/ml/processing"
    prepare = ProcessingStep(
        name="PrepareData",
        step_args=processor.run(
            code=str(ROOT / "src/prepare.py"),
            inputs=[ProcessingInput(source=raw_uri, destination=f"{base}/input")],
            outputs=[
                output("train", f"{base}/output/train"),
                output("test", f"{base}/output/test"),
            ],
        ),
    )
    outputs = prepare.properties.ProcessingOutputConfig.Outputs

    train = ProcessingStep(
        name="TrainModel",
        step_args=processor.run(
            code=str(ROOT / "src/training/train.py"),
            arguments=["--train-fraction", train_fraction.to_string()],
            inputs=[
                ProcessingInput(source=outputs["train"].S3Output.S3Uri,
                                destination=f"{base}/train"),
                ProcessingInput(source=serving_uri, destination=f"{base}/serving"),
            ],
            outputs=[output("model", f"{base}/model")],
        ),
    )
    model_folder = train.properties.ProcessingOutputConfig.Outputs["model"].S3Output.S3Uri

    report = PropertyFile(name="EvaluationReport", output_name="evaluation",
                          path="evaluation.json")
    evaluate = ProcessingStep(
        name="EvaluateModel",
        step_args=processor.run(
            code=str(ROOT / "src/evaluate.py"),
            inputs=[
                ProcessingInput(source=model_folder, destination=f"{base}/model"),
                ProcessingInput(source=outputs["test"].S3Output.S3Uri,
                                destination=f"{base}/test"),
                ProcessingInput(source=config_uri, destination=f"{base}/config"),
            ],
            outputs=[output("evaluation", f"{base}/evaluation")],
        ),
        property_files=[report],
    )

    model = Model(
        image_uri=image_uris.retrieve("sklearn", session.boto_region_name,
                                      version=SKLEARN_VERSION, instance_type="ml.m5.large"),
        model_data=Join(on="/", values=[model_folder, "model.tar.gz"]),
        role=role, sagemaker_session=session,
        env={"SAGEMAKER_PROGRAM": "inference.py",
             "SAGEMAKER_SUBMIT_DIRECTORY": "/opt/ml/model/code"},
    )
    register = ModelStep(
        name="RegisterModel",
        step_args=model.register(
            content_types=["application/json"], response_types=["application/json"],
            inference_instances=["ml.m5.large"], transform_instances=["ml.m5.large"],
            model_package_group_name=MODEL_GROUP,
            approval_status="PendingManualApproval",
            description=Join(on=" ", values=["Passed release gate. Source commit:",
                                             source_commit]),
            model_metrics=ModelMetrics(model_statistics=MetricsSource(
                s3_uri=Join(on="/", values=[
                    evaluate.properties.ProcessingOutputConfig.Outputs["evaluation"]
                    .S3Output.S3Uri, "evaluation.json"]),
                content_type="application/json")),
        ),
    )
    refuse = FailStep(
        name="GateFailed",
        error_message=Join(on=" ", values=[
            "Model refused, not registered. macro_f1 =",
            JsonGet(step_name=evaluate.name, property_file=report,
                    json_path="metrics.macro_f1"),
            "fraud_recall =",
            JsonGet(step_name=evaluate.name, property_file=report,
                    json_path="metrics.fraud_recall")]),
    )
    gate = ConditionStep(
        name="ReleaseGate",
        conditions=[ConditionEquals(
            left=JsonGet(step_name=evaluate.name, property_file=report,
                         json_path="gate.passed"), right=1)],
        if_steps=[register], else_steps=[refuse],
    )
    return Pipeline(
        name=PIPELINE_NAME,
        parameters=[processing_instance, train_fraction, source_commit],
        steps=[prepare, train, evaluate, gate], sagemaker_session=session,
    )


def wait(client, arn, timeout=2700):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.describe_pipeline_execution(PipelineExecutionArn=arn)
        if status["PipelineExecutionStatus"] in {"Succeeded", "Failed", "Stopped"}:
            break
        time.sleep(20)
    steps = client.list_pipeline_execution_steps(PipelineExecutionArn=arn,
                                                 SortOrder="Ascending")
    for step in steps["PipelineExecutionSteps"]:
        print(step["StepName"], step["StepStatus"], step.get("FailureReason", ""))
    print("Pipeline:", status["PipelineExecutionStatus"])
    return status["PipelineExecutionStatus"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-fraction", type=float, default=1.0)
    parser.add_argument("--instance-type", default="ml.t3.medium")
    args = parser.parse_args()

    role, bucket = os.environ["SAGEMAKER_ROLE_ARN"], os.environ["ML_BUCKET"]
    session = PipelineSession(boto_session=boto3.Session(), default_bucket=bucket)
    pipeline = build(session, role, bucket)
    pipeline.upsert(role_arn=role)
    execution = pipeline.start(parameters={
        "TrainFraction": args.train_fraction,
        "ProcessingInstanceType": args.instance_type,
        "SourceCommit": os.environ.get("GITHUB_SHA", "local"),
    })
    print("Started", execution.arn)
    return 0 if wait(boto3.client("sagemaker"), execution.arn) == "Succeeded" else 1


if __name__ == "__main__":
    sys.exit(main())

import io
import json

import pytest

import release

PREFIX = "arn:aws:sagemaker:us-east-1:111122223333:model-package/complaint-triage-classifier/"


class SageMaker:
    def __init__(self, statuses):
        self.packages = {PREFIX + str(v): s for v, s in statuses.items()}
        self.models, self.configs, self.live = {}, {}, None

    def list_model_packages(self, ModelApprovalStatus=None, **_):
        found = [{"ModelPackageArn": a, "ModelApprovalStatus": s}
                 for a, s in reversed(self.packages.items())
                 if ModelApprovalStatus in (None, s)]
        return {"ModelPackageSummaryList": found}

    def describe_model_package(self, ModelPackageName):
        return {"ModelPackageGroupName": release.GROUP,
                "ModelApprovalStatus": self.packages[ModelPackageName]}

    def list_endpoints(self, **_):
        return {"Endpoints": [{"EndpointName": release.ENDPOINT, "EndpointStatus": "InService"}]
                if self.live else []}

    def create_model(self, ModelName, PrimaryContainer, **_):
        self.models[ModelName] = PrimaryContainer

    def create_endpoint_config(self, EndpointConfigName, ProductionVariants):
        self.configs[EndpointConfigName] = ProductionVariants

    def create_endpoint(self, EndpointName, EndpointConfigName):
        assert not self.live
        self.live = EndpointConfigName

    def update_endpoint(self, EndpointName, EndpointConfigName):
        assert self.live
        self.live = EndpointConfigName

    def describe_endpoint(self, **_):
        return {"EndpointStatus": "InService", "EndpointConfigName": self.live}

    def describe_endpoint_config(self, EndpointConfigName):
        return {"ProductionVariants": self.configs[EndpointConfigName]}

    def describe_model(self, ModelName):
        return {"PrimaryContainer": self.models[ModelName]}


class Runtime:
    def __init__(self, wrong=False):
        self.answers = {c["text"]: c["team"] for c in json.loads(release.GOLDEN.read_text())}
        self.wrong = wrong

    def invoke_endpoint(self, Body, **_):
        team = "x" if self.wrong else self.answers[json.loads(Body)["text"]]
        return {"Body": io.BytesIO(json.dumps({"team": team, "confidence": 0.9}).encode())}


def test_latest_approved_is_deployed_not_latest():
    sm = SageMaker({1: "Approved", 2: "Approved", 3: "PendingManualApproval"})
    assert release.deploy(sm, Runtime(), "role") == PREFIX + "2"


def test_rollback_to_previous_approved_version():
    sm = SageMaker({1: "Approved", 2: "Approved"})
    release.deploy(sm, Runtime(), "role")
    assert release.deploy(sm, Runtime(), "role", PREFIX + "1") == PREFIX + "1"
    assert release.deployed_package(sm) == PREFIX + "1"


@pytest.mark.parametrize("status", ["PendingManualApproval", "Rejected"])
def test_unapproved_version_is_refused(status):
    sm = SageMaker({1: status})
    with pytest.raises(release.ReleaseError):
        release.deploy(sm, Runtime(), "role", PREFIX + "1")
    with pytest.raises(release.ReleaseError):
        release.deploy(sm, Runtime(), "role")
    assert sm.live is None


def test_verify_fails_on_wrong_version_or_bad_answers():
    sm = SageMaker({1: "Approved", 2: "Approved"})
    release.deploy(sm, Runtime(), "role")
    with pytest.raises(release.ReleaseError):
        release.verify(sm, Runtime(), PREFIX + "1")
    with pytest.raises(release.ReleaseError):
        release.verify(sm, Runtime(wrong=True), PREFIX + "2")

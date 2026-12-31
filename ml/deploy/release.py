"""Release tooling: list, approve, deploy (or roll back), verify.

  python ml/deploy/release.py list
  python ml/deploy/release.py approve --package-arn ARN --note "why"
  python ml/deploy/release.py deploy                      # latest approved version
  python ml/deploy/release.py deploy --package-arn ARN    # specific version = rollback
  python ml/deploy/release.py verify --package-arn ARN
"""
import argparse
import json
import pathlib
import sys
import time

import boto3

GROUP = "complaint-triage-classifier"
ENDPOINT = "complaint-triage"
GOLDEN = pathlib.Path(__file__).with_name("golden_set.json")
MIN_GOLDEN_CORRECT = 0.8


class ReleaseError(Exception):
    pass


def list_packages(sm, status=None):
    query = {"ModelPackageGroupName": GROUP, "SortBy": "CreationTime", "SortOrder": "Descending"}
    if status:
        query["ModelApprovalStatus"] = status
    return sm.list_model_packages(**query)["ModelPackageSummaryList"]


def select_package(sm, package_arn=None):
    """Return an approved package ARN. Refuses anything that is not approved."""
    if not package_arn:
        approved = list_packages(sm, "Approved")
        if not approved:
            raise ReleaseError("No approved model version. Approve one first.")
        package_arn = approved[0]["ModelPackageArn"]
    package = sm.describe_model_package(ModelPackageName=package_arn)
    if package["ModelPackageGroupName"] != GROUP:
        raise ReleaseError("Model version belongs to a different group.")
    if package["ModelApprovalStatus"] != "Approved":
        raise ReleaseError(f"Refusing to deploy: status is {package['ModelApprovalStatus']}.")
    return package_arn


def endpoint_status(sm):
    """Current status, or None if the endpoint does not exist."""
    found = sm.list_endpoints(NameContains=ENDPOINT)["Endpoints"]
    return next((e["EndpointStatus"] for e in found if e["EndpointName"] == ENDPOINT), None)


def deployed_package(sm):
    endpoint = sm.describe_endpoint(EndpointName=ENDPOINT)
    config = sm.describe_endpoint_config(EndpointConfigName=endpoint["EndpointConfigName"])
    model = sm.describe_model(ModelName=config["ProductionVariants"][0]["ModelName"])
    container = model.get("PrimaryContainer") or model["Containers"][0]
    return container.get("ModelPackageName")


def wait_in_service(sm, timeout=1200, pause=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        endpoint = sm.describe_endpoint(EndpointName=ENDPOINT)
        status = endpoint["EndpointStatus"]
        if status == "InService":
            return
        if status in {"Failed", "OutOfService", "UpdateRollbackFailed"}:
            raise ReleaseError(f"Endpoint is {status}: {endpoint.get('FailureReason', '')}")
        time.sleep(pause)
    raise ReleaseError("Timed out waiting for the endpoint.")


def deploy(sm, runtime, role, package_arn=None, memory=2048, concurrency=2):
    package_arn = select_package(sm, package_arn)
    status = endpoint_status(sm)
    if status not in {None, "InService"}:
        raise ReleaseError(f"Endpoint is {status}; wait for it, or delete it if it failed.")

    name = f"{ENDPOINT}-v{package_arn.rsplit('/', 1)[-1]}-{int(time.time())}"
    sm.create_model(ModelName=name, ExecutionRoleArn=role,
                    PrimaryContainer={"ModelPackageName": package_arn})
    sm.create_endpoint_config(EndpointConfigName=name, ProductionVariants=[{
        "VariantName": "live", "ModelName": name,
        "ServerlessConfig": {"MemorySizeInMB": memory, "MaxConcurrency": concurrency}}])
    action = sm.update_endpoint if status else sm.create_endpoint
    action(EndpointName=ENDPOINT, EndpointConfigName=name)
    print(f"{'Updating' if status else 'Creating'} {ENDPOINT} with {package_arn}")
    wait_in_service(sm)
    return verify(sm, runtime, package_arn)


def verify(sm, runtime, expected_arn):
    """Prove which version is live, then check its answers on a fixed set."""
    live = deployed_package(sm)
    if live != expected_arn:
        raise ReleaseError(f"Live version is {live}, expected {expected_arn}")
    cases = json.loads(GOLDEN.read_text())
    correct = 0
    for case in cases:
        reply = runtime.invoke_endpoint(EndpointName=ENDPOINT, ContentType="application/json",
                                        Body=json.dumps({"text": case["text"]}))
        answer = json.loads(reply["Body"].read())
        correct += answer["team"] == case["team"]
        print(f"  {answer['team']:<18} {answer['confidence']:.2f}  expected {case['team']}")
    if correct / len(cases) < MIN_GOLDEN_CORRECT:
        raise ReleaseError(f"Golden set: only {correct}/{len(cases)} correct")
    print(f"VERIFIED live={live} golden={correct}/{len(cases)}")
    return live


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["list", "approve", "deploy", "verify"])
    parser.add_argument("--package-arn")
    parser.add_argument("--note", default="")
    parser.add_argument("--role-arn")
    args = parser.parse_args()
    sm = boto3.client("sagemaker")
    try:
        if args.command == "list":
            for item in list_packages(sm):
                print(item["ModelPackageArn"], item["ModelApprovalStatus"], item["CreationTime"])
        elif args.command == "approve":
            if not args.package_arn or not args.note:
                raise ReleaseError("approve needs --package-arn and --note")
            sm.update_model_package(ModelPackageArn=args.package_arn,
                                    ModelApprovalStatus="Approved",
                                    ApprovalDescription=args.note)
            print("Approved", args.package_arn)
        elif args.command == "deploy":
            if not args.role_arn:
                raise ReleaseError("deploy needs --role-arn")
            deploy(sm, boto3.client("sagemaker-runtime"), args.role_arn, args.package_arn)
        else:
            if not args.package_arn:
                raise ReleaseError("verify needs --package-arn")
            verify(sm, boto3.client("sagemaker-runtime"), args.package_arn)
    except ReleaseError as error:
        print("ERROR:", error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

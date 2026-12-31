#!/usr/bin/env bash
# Delete everything this project created. Capture your evidence first.
set -uo pipefail
export AWS_DEFAULT_REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:?Set AWS_REGION first}}"
read -rp "Delete ALL complaint-triage resources in $AWS_DEFAULT_REGION? Type yes: " answer
[ "$answer" = yes ] || exit 1
names() { aws sagemaker "$1" --name-contains complaint-triage --query "$2" --output text; }
aws sagemaker delete-endpoint --endpoint-name complaint-triage
for n in $(names list-endpoint-configs 'EndpointConfigs[].EndpointConfigName'); do
  aws sagemaker delete-endpoint-config --endpoint-config-name "$n"; done
for n in $(names list-models 'Models[].ModelName'); do
  aws sagemaker delete-model --model-name "$n"; done
for a in $(aws sagemaker list-model-packages \
  --model-package-group-name complaint-triage-classifier \
  --query 'ModelPackageSummaryList[].ModelPackageArn' --output text); do
  aws sagemaker delete-model-package --model-package-name "$a"; done
aws sagemaker delete-pipeline --pipeline-name complaint-triage-training >/dev/null
aws cloudformation delete-stack --stack-name complaint-triage-app
aws cloudformation wait stack-delete-complete --stack-name complaint-triage-app
bucket="complaint-triage-$(aws sts get-caller-identity --query Account --output text)-$AWS_DEFAULT_REGION"
aws s3 rm "s3://$bucket" --recursive --quiet
aws cloudformation delete-stack --stack-name complaint-triage-bootstrap
aws cloudformation wait stack-delete-complete --stack-name complaint-triage-bootstrap
echo "Remaining endpoints (should be empty):"; names list-endpoints 'Endpoints[].EndpointName'
echo "Remaining stacks (should be empty):"
aws cloudformation describe-stacks \
  --query "Stacks[?starts_with(StackName,'complaint-triage')].[StackName,StackStatus]" --output text
echo "SageMaker job logs stay in CloudWatch under /aws/sagemaker/."

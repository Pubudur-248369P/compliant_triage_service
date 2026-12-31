#!/usr/bin/env bash
# Deploy the API. Usage: scripts/deploy_app.sh [FAILURE_MODE]
# FAILURE_MODE: none (default) bedrock_down invalid_output unsafe_output classifier_down
# Default model: Amazon Nova Lite through its Asia Pacific inference profile. To use another,
# set BEDROCK_MODEL (the model) and BEDROCK_PROFILE (its inference profile ID).
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_DEFAULT_REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:?Set AWS_REGION first}}"
bucket="complaint-triage-$(aws sts get-caller-identity --query Account --output text)-$AWS_DEFAULT_REGION"
packaged=$(mktemp)
model="${BEDROCK_MODEL:-amazon.nova-lite-v1:0}"
aws cloudformation package --template-file app/template.yaml --s3-bucket "$bucket" \
  --s3-prefix app --output-template-file "$packaged" >/dev/null
aws cloudformation deploy --stack-name complaint-triage-app --template-file "$packaged" \
  --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --no-fail-on-empty-changeset \
  --parameter-overrides "FailureMode=${1:-none}" \
  "BedrockModelId=${BEDROCK_PROFILE:-apac.$model}" \
  "BedrockFoundationModel=$model"
aws cloudformation describe-stacks --stack-name complaint-triage-app \
  --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" --output table

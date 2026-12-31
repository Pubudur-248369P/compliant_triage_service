#!/usr/bin/env bash
# One-time AWS setup. Usage: scripts/bootstrap.sh GITHUB_OWNER/REPO [EMAIL_FOR_BUDGET_ALERTS]
set -euo pipefail
[ $# -ge 1 ] || { echo "Usage: $0 OWNER/REPO [EMAIL]"; exit 1; }
cd "$(dirname "$0")/.."
export AWS_DEFAULT_REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:?Set AWS_REGION first}}"
prefix=$(curl -fsS "https://api.github.com/repos/$1" | python3 -c '
import json, sys
r = json.load(sys.stdin)
owner, repo = r["full_name"].split("/")
# GitHub changed the login subject for repositories created after 15 July 2026.
new = r["created_at"] >= "2026-07-15"
ids = (owner, r["owner"]["id"], repo, r["id"])
print("repo:%s@%s/%s@%s" % ids if new else "repo:%s/%s" % (owner, repo))
')
echo "Trusting only: $prefix"
aws cloudformation deploy --stack-name complaint-triage-bootstrap \
  --template-file infra/bootstrap.yaml --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides "GitHubSubjectPrefix=$prefix" "BudgetEmail=${2:-}"
out() { aws cloudformation describe-stacks --stack-name complaint-triage-bootstrap \
  --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
echo
echo "Add these in GitHub > Settings > Secrets and variables > Actions > Variables:"
echo "  AWS_REGION           $AWS_DEFAULT_REGION"
echo "  AWS_BUILD_ROLE_ARN   $(out BuildRoleArn)"
echo "  AWS_DEPLOY_ROLE_ARN  $(out DeployRoleArn)"
echo "  SAGEMAKER_ROLE_ARN   $(out SageMakerRoleArn)"
echo "  ML_BUCKET            $(out BucketName)"

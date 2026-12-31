# Run guide

Use **AWS CloudShell** (terminal icon in the AWS top bar). It uses your account's own region. Steps 1-3 are done once.
Take screenshots as you go: see the [screenshot guide](screenshot-guide.md). For the video, see the
[demo script](demo-script.md).

## 0. Check your quota first
```bash
aws service-quotas list-service-quotas --service-code sagemaker --output text \
 --query "Quotas[?contains(QuotaName,'ml.t3.medium for') || contains(QuotaName,'erverless')].[QuotaName,Value]"
```
`ml.t3.medium for processing job usage` and the serverless values must be 1 or more. Training job
quota is not needed.

## 1. Put the code on GitHub
1. On github.com, create an empty **public** repository. Do not add a README.
2. Unzip the project on your computer and open a terminal in the `complaint-triage-ai` folder.
3. Run this with your own details. If Git asks you to sign in, use the browser window it opens.
```bash
git init -b main
git add .
git commit -m "Complaint triage service"
git remote add origin https://github.com/OWNER/REPO.git
git push -u origin main
```
4. Check that `.github/workflows` is visible on GitHub. The **CI** run should turn green; the
   training run is skipped until step 3 is done.

## 2. Set up AWS
In CloudShell:
```bash
git clone https://github.com/OWNER/REPO.git && cd REPO
pip install --user boto3
bash scripts/bootstrap.sh OWNER/REPO you@example.com
```

## 3. Connect GitHub to AWS
1. **Settings > Secrets and variables > Actions > Variables**: add the five values that the script
   printed. They are not secrets, and no AWS keys are needed.
2. **Settings > Environments**: create `production` and add yourself as a required reviewer.

## 4. Train and register
**Actions > Train and register model > Run workflow.** If your quota is for another machine type,
enter that type. To show the gate in the cloud, run it again with `train_fraction` = `0.01`; that
run is meant to fail at `GateFailed`.

## 5. Approve
```bash
python3 ml/deploy/release.py list
python3 ml/deploy/release.py approve --package-arn ARN --note "Metrics reviewed, limits met"
```

## 6. Deploy
**Actions > Deploy approved model > Run workflow**, leave the ARN empty, and approve the
`production` prompt. The log must end with `VERIFIED live=...`.

## 7. Deploy and call the API
```bash
bash scripts/deploy_app.sh
URL=...   # ApiUrl from the table
python3 scripts/call_api.py $URL events/normal.json --unsigned   # 403
python3 scripts/call_api.py $URL events/normal.json              # 201, summary
python3 scripts/call_api.py $URL events/sensitive.json           # masked text
python3 scripts/call_api.py $URL events/injection.json           # prompt attack
```
If the first signed call reports `CLASSIFIER_UNAVAILABLE`, the endpoint was waking up. Repeat it.

## 8. Show the failures
```bash
for mode in bedrock_down invalid_output unsafe_output; do
  bash scripts/deploy_app.sh $mode >/dev/null
  echo "== $mode"; python3 scripts/call_api.py $URL events/normal.json
done
bash scripts/deploy_app.sh   # back to normal
```

## 9. Clean up, after capturing the evidence
```bash
bash scripts/cleanup.sh
```

## Problems
| Message | Fix |
|---|---|
| `ResourceLimitExceeded` in the pipeline | Request quota, or use a machine type that you have quota for |
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | Run `bootstrap.sh` again with the exact repository name |
| `ResourceLimitExceeded` when deploying | Lower `concurrency` in `ml/deploy/release.py` to 1 |
| Every summary is `BEDROCK_UNAVAILABLE` | Test the model in the Bedrock playground, then `export BEDROCK_MODEL=... BEDROCK_PROFILE=...` and run `deploy_app.sh` again |
| Normal complaints are `GUARDRAIL_BLOCKED` | See which rule fired in the guardrail's test window |

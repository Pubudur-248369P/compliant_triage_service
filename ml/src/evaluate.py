"""Pipeline step 3: score the model and apply the release gate.

The gate decision is made here, once, so the local test and the cloud pipeline use the
same logic. The pipeline's ConditionStep only reads gate.passed.
"""
import argparse
import json
import os
import tarfile

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, recall_score


def apply_gate(metrics, criteria):
    checks = [
        ("macro_f1", metrics["macro_f1"], criteria["min_macro_f1"]),
        ("fraud_recall", metrics["fraud_recall"], criteria["min_fraud_recall"]),
        ("lowest_team_recall", metrics["lowest_team_recall"], criteria["min_any_team_recall"]),
        ("test_rows", metrics["test_rows"], criteria["min_test_rows"]),
    ]
    # "not (value >= limit)" also fails a NaN metric.
    failures = [f"{n} {v} is below {limit}" for n, v, limit in checks if not (v >= limit)]
    return {"passed": 0 if failures else 1, "failures": failures}


def score(model, test):
    predicted = model.predict(test["text"])
    teams = sorted(test["team"].unique())
    recalls = recall_score(test["team"], predicted, labels=teams, average=None, zero_division=0)
    by_team = {t: round(float(r), 4) for t, r in zip(teams, recalls)}
    return {
        "accuracy": round(float(accuracy_score(test["team"], predicted)), 4),
        "macro_f1": round(float(f1_score(test["team"], predicted, average="macro")), 4),
        "fraud_recall": by_team.get("fraud_security", 0.0),
        "lowest_team_recall": min(by_team.values()),
        "recall_by_team": by_team,
        "test_rows": int(len(test)),
    }


def main():
    base = "/opt/ml/processing"
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=f"{base}/model")
    parser.add_argument("--test", default=f"{base}/test")
    parser.add_argument("--config", default=f"{base}/config")
    parser.add_argument("--output", default=f"{base}/evaluation")
    args = parser.parse_args()

    archive = os.path.join(args.model, "model.tar.gz")
    if os.path.exists(archive):
        with tarfile.open(archive) as tar:  # made by our own training step
            tar.extractall(args.model)
    model = joblib.load(os.path.join(args.model, "model.joblib"))
    test = pd.read_csv(os.path.join(args.test, "test.csv"))
    with open(os.path.join(args.config, "release_criteria.json")) as handle:
        criteria = json.load(handle)

    metrics = score(model, test)
    report = {"metrics": metrics, "criteria": criteria, "gate": apply_gate(metrics, criteria)}
    os.makedirs(args.output, exist_ok=True)
    with open(os.path.join(args.output, "evaluation.json"), "w") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

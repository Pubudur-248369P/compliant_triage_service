"""Pipeline step 2: train the team classifier and package it for serving.

Runs locally and as a SageMaker processing job.
"""
import argparse
import os
import tarfile

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", default="/opt/ml/processing/train")
    parser.add_argument("--model-dir", default="/opt/ml/processing/model")
    parser.add_argument("--serving-code", default="/opt/ml/processing/serving/inference.py")
    parser.add_argument("--regularisation-c", type=float, default=5.0)
    # Below 1.0 this makes a deliberately weak model, used to show the gate refusing it.
    parser.add_argument("--train-fraction", type=float, default=1.0)
    args = parser.parse_args()

    data = pd.read_csv(os.path.join(args.train, "train.csv"))
    if args.train_fraction < 1.0:
        data = data.sample(frac=args.train_fraction, random_state=42)

    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, lowercase=True),
        LogisticRegression(C=args.regularisation_c, max_iter=1000, class_weight="balanced"),
    )
    model.fit(data["text"], data["team"])

    os.makedirs(args.model_dir, exist_ok=True)
    model_file = os.path.join(args.model_dir, "model.joblib")
    joblib.dump(model, model_file)
    # Ship the serving code inside the artifact, so a registered version is self-contained.
    with tarfile.open(os.path.join(args.model_dir, "model.tar.gz"), "w:gz") as tar:
        tar.add(model_file, "model.joblib")
        tar.add(args.serving_code, "code/inference.py")
    os.remove(model_file)
    print(f"Trained on {len(data)} rows")


if __name__ == "__main__":
    main()

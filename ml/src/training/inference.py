"""SageMaker scikit-learn serving handlers. Request: {"text": "..."}"""
import json
import os

import joblib


def model_fn(model_dir):
    return joblib.load(os.path.join(model_dir, "model.joblib"))


def input_fn(body, content_type):
    if content_type != "application/json":
        raise ValueError("Content type must be application/json")
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8")
    text = json.loads(body).get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("'text' must be a non-empty string")
    return text


def predict_fn(text, model):
    scores = model.predict_proba([text])[0]
    best = int(scores.argmax())
    return {"team": str(model.classes_[best]), "confidence": round(float(scores[best]), 4)}


def output_fn(prediction, accept):
    return json.dumps(prediction), "application/json"

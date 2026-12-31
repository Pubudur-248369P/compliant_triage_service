"""Run prepare, train and evaluate locally for a good and a deliberately weak model.

Exits 0 only if the good model passes the gate and the weak model is refused.
"""
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "ml" / "src"


def run(script, *args):
    subprocess.run([sys.executable, str(script), *map(str, args)], check=True,
                   stdout=subprocess.DEVNULL)


def evaluate(work, name, fraction):
    model = work / name
    model.mkdir()
    run(SRC / "training/train.py", "--train", work / "data/train", "--model-dir", model,
        "--serving-code", SRC / "training/inference.py", "--train-fraction", fraction)
    run(SRC / "evaluate.py", "--model", model, "--test", work / "data/test",
        "--config", ROOT / "ml/config", "--output", work / f"{name}-report")
    return json.loads((work / f"{name}-report/evaluation.json").read_text())


def main():
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)
        run(SRC / "prepare.py", "--input", ROOT / "ml/data/raw", "--output", work / "data")
        reports = {"good": evaluate(work, "good", 1.0), "weak": evaluate(work, "weak", 0.01)}
    for name, report in reports.items():
        passed = report["gate"]["passed"]
        print(f"\n=== {name} model ===")
        print(json.dumps(report["metrics"], indent=2))
        print("GATE PASSED: would be registered as PendingManualApproval" if passed
              else "GATE FAILED: would NOT be registered")
        for reason in report["gate"]["failures"]:
            print("  -", reason)
    return 0 if reports["good"]["gate"]["passed"] and not reports["weak"]["gate"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

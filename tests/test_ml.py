import json

import pytest

import evaluate
import inference
import prepare
from app import TEAMS

CRITERIA = {"min_macro_f1": .85, "min_fraud_recall": .85, "min_any_team_recall": .75,
            "min_test_rows": 1000}
GOOD = {"macro_f1": .9, "fraud_recall": .9, "lowest_team_recall": .8, "test_rows": 3000}


def test_gate_accepts_a_good_model():
    assert evaluate.apply_gate(GOOD, CRITERIA) == {"passed": 1, "failures": []}


@pytest.mark.parametrize("change", [{"macro_f1": .84}, {"fraud_recall": .5},
                                    {"lowest_team_recall": .7}, {"test_rows": 10},
                                    {"macro_f1": float("nan")}])
def test_gate_refuses_each_weakness(change):
    result = evaluate.apply_gate({**GOOD, **change}, CRITERIA)
    assert result["passed"] == 0 and len(result["failures"]) == 1


def test_all_77_intents_are_mapped_and_teams_match_the_api():
    assert len(prepare.INTENT_TO_TEAM) == 77
    assert set(prepare.TEAM_INTENTS) == TEAMS


def test_inference_rejects_bad_input():
    assert inference.input_fn(json.dumps({"text": "hi"}), "application/json") == "hi"
    for body, kind in (("{}", "application/json"), ('{"text": "x"}', "text/csv")):
        with pytest.raises(ValueError):
            inference.input_fn(body, kind)

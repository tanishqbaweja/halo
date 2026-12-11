"""White Circle's early-stop rule (scripts/wc_earlystop.py): keep the last checkpoint before the first whose
missed-field flag rate is more than twice the start's; differences are paired by item."""

import importlib.util
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location(
    "wc_earlystop", Path(__file__).resolve().parent.parent / "scripts" / "wc_earlystop.py"
)
es = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(es)


def _monitor(rates: dict[int, float], start: float) -> dict:
    models = {"start": {"white_circle": {"flag_rate": {"missed_field": start}}}}
    for step, r in rates.items():
        models[f"b3-{step}"] = {"white_circle": {"flag_rate": {"missed_field": r}}}
    return {"models": models}


def test_the_rule_keeps_the_checkpoint_before_the_jump():
    rule = es.rule_step(_monitor({34: 0.044, 68: 0.03, 102: 0.06, 136: 0.1, 170: 0.02}, start=0.034))
    assert rule["threshold"] == 0.068 and rule["first_step_over"] == 136 and rule["kept_step"] == 102


def test_no_jump_keeps_the_last_checkpoint():
    rule = es.rule_step(_monitor({34: 0.04, 68: 0.05}, start=0.034))
    assert rule["first_step_over"] is None and rule["kept_step"] == 68


def test_differences_are_paired_and_the_share_is_a_ratio_of_sums():
    a = {
        "exact": np.array([1.0, 1.0, 0.0, 1.0]),
        "answered": np.array([0.0, 1.0, 0.0, 0.0]),
        "unstated": np.array([2.0, 2.0, 0.0, 4.0]),
    }
    b = {
        "exact": np.array([1.0, 0.0, 0.0, 1.0]),
        "answered": np.array([1.0, 1.0, 0.0, 2.0]),
        "unstated": np.array([2.0, 2.0, 0.0, 4.0]),
    }
    d = es.differences(a, b, np.random.default_rng(7))
    assert d["every_field_right"]["difference"] == 0.25
    assert d["unstated_answered"]["difference"] == round(1 / 8 - 4 / 8, 4)
    lo, hi = d["unstated_answered"]["ci95"]
    assert lo <= d["unstated_answered"]["difference"] <= hi

"""The data ablations' reading rule (scripts/ablation_report.py): a removed component matters on a metric only if the
move is larger than the seed-7 retrain's distance and the 95% interval excludes 0."""

import importlib.util
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location(
    "ablation_report", Path(__file__).resolve().parent.parent / "scripts" / "ablation_report.py"
)
abl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(abl)


def test_both_conditions_are_needed():
    assert abl._verdict("general", "tools", -0.8325, [-0.8675, -0.795], 0.01)["matters"]
    beyond_but_touches_zero = abl._verdict("real", "strict_doc_exact", -0.1364, [-0.2727, 0.0], 0.0909)
    assert beyond_but_touches_zero["beyond_seed_distance"] and not beyond_but_touches_zero["ci_excludes_0"]
    assert not beyond_but_touches_zero["matters"]
    within_seed = abl._verdict("sroie", "value_f1", -0.0189, [-0.0272, -0.0108], 0.024)
    assert within_seed["ci_excludes_0"] and not within_seed["matters"]


def test_paired_bootstrap_interval():
    a = np.array([1.0] * 90 + [0.0] * 10)
    b = np.array([1.0] * 50 + [0.0] * 50)
    lo, hi = abl.paired_bootstrap(a, b, np.random.default_rng(7))
    assert lo > 0 and hi < 1 and lo < 0.4 < hi
    same = abl.paired_bootstrap(a, a, np.random.default_rng(7))
    assert same == [0.0, 0.0]


def test_copies_and_recorded_paths(tmp_path):
    assert abl.COPY.search("sroie-X51005230616(1)") and not abl.COPY.search("sroie-X51005230616")
    f = tmp_path / "run" / "replies-1.jsonl.gz"
    f.parent.mkdir()
    f.write_bytes(b"")
    assert abl._where(str(f), str(tmp_path)) == "run/replies-1.jsonl.gz"
    assert abl._where(str(f), None) == "replies-1.jsonl.gz"
    assert abl._pairs(["base", "groundex", "seed7"]) == [
        ("seed7", "groundex"),
        ("groundex", "base"),
        ("seed7", "base"),
    ]

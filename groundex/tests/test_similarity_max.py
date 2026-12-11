"""The similarity maximum's units (scripts/similarity_max.py): a training row and an evaluation item with the same
fields and document give the same user message and prompt, so whole-prompt similarity compares like with like."""

import importlib.util
from pathlib import Path

import numpy as np

from groundex import prompt

_spec = importlib.util.spec_from_file_location(
    "similarity_max", Path(__file__).resolve().parent.parent / "scripts" / "similarity_max.py"
)
sim = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sim)

ITEM = {
    "id": "x-1",
    "fields": [{"name": "total", "type": "number", "description": "The amount due."}],
    "document": "Invoice 7\nTotal due: $1,250.50\n",
}


def test_units_of_an_item_match_a_training_row_built_from_it():
    reply = '{"total": {"value": 1250.5, "evidence": "Total due: $1,250.50"}}'
    row = {"messages": prompt.messages(ITEM) + [{"role": "assistant", "content": reply}]}
    assert sim.item_text(ITEM, "document") == ITEM["document"]
    assert sim.item_text(ITEM, "user") == sim.unit_text(row["messages"], "user")
    assert sim.item_text(ITEM, "prompt") == sim.unit_text(row["messages"], "prompt")
    assert sim.item_text(ITEM, "prompt").startswith(prompt.SYSTEM_PROMPT)
    assert reply not in sim.unit_text(row["messages"], "prompt")


def test_identical_texts_score_one_and_the_high_count_is_unit_specific():
    texts = [sim.item_text(ITEM, "user")]
    shs = [sim.shingles(x) for x in texts]
    vocab = {h: k for k, h in enumerate(sorted(shs[0]))}
    t = sim.matrix(shs, vocab)
    sizes = np.array([len(shs[0])], dtype=np.float64)
    out = sim.set_stats([("x-1", texts[0])], vocab, t, sizes, high=True)
    assert out["max_jaccard"] == 1.0 and out["documents_at_or_above_0_8"] == 1
    assert "documents_at_or_above_0_8" not in sim.set_stats([("x-1", texts[0])], vocab, t, sizes, high=False)

"""Tests of the SFT, RL, rewrite and real-document builders."""

from __future__ import annotations

import json

from groundex.generate import generate, make_item
from groundex.prompt import gold_answer
from groundex.real import build as build_real
from groundex.rewrite import accept
from groundex.rl import build_rows, reward
from groundex.score import score_item
from groundex.sft import build as build_sft


def test_sft_rows_end_with_the_reference_answer():
    items = generate("train", 2, 20)
    general = [
        {
            "id": f"g{i}",
            "source": "x",
            "messages": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}],
        }
        for i in range(50)
    ]
    rows = build_sft(items, general, general_share=0.2, seed=0)
    ext = [r for r in rows if r["source"].startswith("groundex/")]
    assert len(ext) == 20 and len(rows) == 25
    by_id = {i["id"]: i for i in items}
    for r in ext:
        assert [m["role"] for m in r["messages"]] == ["system", "user", "assistant"]
        assert r["messages"][-1]["content"] == gold_answer(by_id[r["id"]])


def test_rl_reward_orders_completions():
    it = make_item("train", 4, 1)
    gold = gold_answer(it)
    worse = json.loads(gold)
    worse[next(iter(worse))] = None if worse[next(iter(worse))] else {"value": "x", "evidence": "x"}
    assert reward(it, gold) == 1.0 > reward(it, json.dumps(worse)) > reward(it, "not json") == 0.0
    rows, stats = build_rows({it["id"]: it}, [{"id": it["id"], "completions": [gold, gold]}])
    assert rows == [] and stats["dropped_flat"] == 1


def test_rewrite_keeps_gold_exact_and_rejects_changes():
    kept = 0
    for i in range(60):
        it = make_item("train", 9, i)
        a = accept(it, it["document"])
        if a is None:
            continue
        kept += 1
        assert score_item(a, gold_answer(a))["exact"]
        assert accept(it, it["document"] + "\nCall 0800 123 456") is None
    assert kept > 30


def test_real_build_checks_evidence(tmp_path):
    doc = "ACME Corp\nIRS Employer Identification No. 12-3456789\nIncorporated in Delaware"
    raw = tmp_path / "raw.jsonl"
    raw.write_text(json.dumps({"source_url": "u", "markdown": doc}) + "\n", encoding="utf-8")
    labels = tmp_path / "labels.jsonl"
    labels.write_text(
        json.dumps(
            {
                "source_url": "u",
                "fields": [
                    {
                        "name": "ein",
                        "type": "string",
                        "description": "d",
                        "value": "12-3456789",
                        "evidence": "IRS Employer Identification No. 12-3456789",
                        "surface": "12-3456789",
                    },
                    {"name": "fax", "type": "string", "description": "d", "value": None},
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "items.jsonl"
    build_real(str(raw), str(labels), str(out))
    item = json.loads(out.read_text(encoding="utf-8"))
    assert item["gold"]["fax"] is None
    assert score_item(item, gold_answer(item))["exact"]

# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "m3_crosscheck.py"


def _load():
    spec = importlib.util.spec_from_file_location(
        "m3_crosscheck_under_test", str(MODULE_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_collect_matches_all_seven_pairs():
    rows = _load().collect()
    assert len(rows) == 7
    assert [row["match"] for row in rows] == [True] * 7


def test_rules_cover_r1_r2_and_r2r4():
    rows = _load().collect()
    rules = [row["engine"]["rule_id"] for row in rows]
    assert rules == ["R1", "R1", "R1", "R1", "R2/R4", "R2", "R2"]


def test_expert_labels_are_parsed_from_notes():
    rows = _load().collect()
    assert [row["expert"] for row in rows] == [
        "甲", "甲", "甲", "甲", "说不清", "乙", "乙",
    ]


def test_collect_flags_http_mismatch(monkeypatch):
    module = _load()
    monkeypatch.setattr(
        module,
        "_post_by_ids",
        lambda base_url, pair, timeout=10.0: {
            "verdict": 99,
            "rule_id": "R0",
            "reason": "wrong",
        },
    )
    rows = module.collect(base_url="http://stub")
    assert all(not row["match"] for row in rows)


def test_render_markdown_lists_all_pairs():
    module = _load()
    text = module.render_markdown(module.collect())
    assert "R2/R4" in text
    assert "规则冲突" in text
    for pair_id in ("p01", "p02", "p03", "p04", "p05", "p06", "p07"):
        assert pair_id in text


def test_main_writes_outputs(tmp_path):
    module = _load()
    md = tmp_path / "m3-evidence.md"
    js = tmp_path / "m3-evidence.json"
    assert module.main(["--out", str(md), "--json-out", str(js)]) == 0
    assert len(json.loads(js.read_text(encoding="utf-8"))) == 7
    assert "M3 七组真规程对拍证据" in md.read_text(encoding="utf-8")

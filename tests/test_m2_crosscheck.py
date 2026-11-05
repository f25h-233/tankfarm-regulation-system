# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "m2_crosscheck.py"


def _load():
    spec = importlib.util.spec_from_file_location("m2_crosscheck_under_test", str(MODULE_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_six_cases_cover_required_rules():
    module = _load()
    assert [case["rule_id"] for case in module.M2_CASES] == [
        "R2",
        "R4",
        "R2/R4",
        "R0",
        "R0b",
        "R3",
    ]


def test_collect_matches_all_cases_locally():
    module = _load()
    rows = module.collect()
    assert len(rows) == 6
    assert [row["match"] for row in rows] == [True] * 6


def test_collect_flags_http_mismatch(monkeypatch):
    module = _load()

    def fake_post(base_url, payload, timeout=10.0):
        return {"verdict": 99, "rule_id": "R0", "reason": "wrong", "trace": []}

    monkeypatch.setattr(module, "_post_json", fake_post)
    rows = module.collect(base_url="http://stub")
    assert all(not row["match"] for row in rows)


def test_render_markdown_lists_all_rows():
    module = _load()
    text = module.render_markdown(module.collect())
    assert "R2/R4" in text
    assert "规则冲突" in text
    assert text.count("| 1 |") == 3


def test_main_writes_outputs(tmp_path):
    module = _load()
    md = tmp_path / "m2-evidence.md"
    js = tmp_path / "m2-evidence.json"
    code = module.main(["--out", str(md), "--json-out", str(js)])
    assert code == 0
    assert len(json.loads(js.read_text(encoding="utf-8"))) == 6
    assert "M2 六例对拍证据" in md.read_text(encoding="utf-8")

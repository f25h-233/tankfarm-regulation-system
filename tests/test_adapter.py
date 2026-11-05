import ast
import importlib.util
import json
from pathlib import Path

import pytest

from arbiter.rules import arbitrate
from tests.cases import CASES

ROOT = Path(__file__).resolve().parents[1]
ADAPTER_PATH = ROOT / "arbiter" / "agentarts_adapter.py"


def _load_adapter():
    spec = importlib.util.spec_from_file_location(
        "agentarts_adapter_under_test", str(ADAPTER_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_build_module():
    spec = importlib.util.spec_from_file_location(
        "build_adapter_under_test", str(ROOT / "scripts" / "build_adapter.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_generated_adapter_is_up_to_date():
    build_adapter = _load_build_module()
    assert ADAPTER_PATH.read_text(encoding="utf-8") == build_adapter.build_source()


def test_adapter_source_is_python39_syntax():
    source = ADAPTER_PATH.read_text(encoding="utf-8")
    ast.parse(source, filename=str(ADAPTER_PATH), feature_version=(3, 9))
    tree = ast.parse(source)
    annotations = []
    for node in ast.walk(tree):
        if isinstance(node, ast.arg) and node.annotation is not None:
            annotations.append(node.annotation)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
            annotations.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
    pepe604 = []
    for annotation in annotations:
        for inner in ast.walk(annotation):
            if isinstance(inner, ast.BinOp) and isinstance(inner.op, ast.BitOr):
                pepe604.append(ast.dump(annotation))
    assert pepe604 == []


def test_adapter_imports_only_stdlib():
    tree = ast.parse(ADAPTER_PATH.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported == set()


def test_adapter_has_no_forbidden_calls():
    tree = ast.parse(ADAPTER_PATH.read_text(encoding="utf-8"))
    called = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            called.add(node.func.id)
    assert called.isdisjoint({"open", "exec", "eval", "compile", "__import__"})


def _to_flat(payload):
    """Convert a nested case payload to the flat AgentArts parameter shape."""
    if not isinstance(payload, dict):
        return payload
    flat = {"has_conflict": payload.get("has_conflict")}
    for side in ("a", "b"):
        clause = payload.get("clause_" + side)
        if isinstance(clause, dict):
            if "level" in clause:
                flat[side + "_level"] = clause["level"]
            if "effective_date" in clause:
                flat[side + "_effective"] = clause["effective_date"]
            if "scope" in clause:
                flat[side + "_scope"] = clause["scope"]
    return flat


def test_adapter_matches_engine_on_all_cases():
    adapter = _load_adapter()
    for case in CASES:
        assert (
            adapter.main(case["payload"])["verdict"]
            == arbitrate(case["payload"])["verdict"]
        ), case["name"]


def test_adapter_accepts_flat_shape_for_all_cases():
    adapter = _load_adapter()
    for case in CASES:
        result = adapter.main(_to_flat(case["payload"]))
        assert result["verdict"] == case["verdict"], case["name"]


def test_flat_and_nested_inputs_return_identical_results():
    adapter = _load_adapter()
    nested = {
        "has_conflict": 1,
        "clause_a": {"level": 4, "effective_date": "2008-12-01"},
        "clause_b": {"level": 4, "effective_date": "2018-06-01"},
    }
    flat = {
        "has_conflict": 1,
        "a_level": 4,
        "a_effective": "2008-12-01",
        "b_level": 4,
        "b_effective": "2018-06-01",
    }
    assert adapter.main(nested) == adapter.main(flat)


def test_nested_fields_win_over_flat_fields():
    adapter = _load_adapter()
    payload = {
        "has_conflict": 1,
        "a_level": 5,
        "a_effective": "2020-01-01",
        "b_level": 4,
        "b_effective": "2010-01-01",
        "clause_a": {"id": "a", "level": 3, "effective_date": "2020-01-01"},
    }
    # Without the nested override, flat a_level=5 would lose to b_level=4 (verdict 2).
    assert adapter.main(payload)["verdict"] == 1


def test_malformed_nested_clause_is_not_repaired_by_flat_fields():
    adapter = _load_adapter()
    payload = {
        "has_conflict": 1,
        "a_level": 4,
        "a_effective": "2008-12-01",
        "b_level": 4,
        "b_effective": "2018-06-01",
        "clause_a": "oops",
    }
    assert adapter.main(payload)["verdict"] == 0


def test_adapter_returns_int_verdict_and_reason():
    adapter = _load_adapter()
    result = adapter.main(
        {
            "has_conflict": 1,
            "clause_a": {"level": 4, "effective_date": "2008-12-01"},
            "clause_b": {"level": 4, "effective_date": "2018-06-01"},
        }
    )
    assert result["verdict"] == 2
    assert isinstance(result["verdict"], int)
    assert not isinstance(result["verdict"], bool)
    assert isinstance(result["reason"], str) and result["reason"]


def test_adapter_returns_rule_id_and_trace_json():
    adapter = _load_adapter()
    payload = CASES[0]["payload"]
    expected = arbitrate(payload)
    result = adapter.main(payload)
    assert result["rule_id"] == expected["rule_id"] == "R2"
    assert json.loads(result["trace_json"]) == expected["trace"]


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_adapter_rule_id_and_trace_match_engine_for_all_cases(case):
    adapter = _load_adapter()
    expected = arbitrate(case["payload"])
    for args in (case["payload"], _to_flat(case["payload"])):
        result = adapter.main(args)
        assert result["rule_id"] == case["rule_id"], case["name"]
        assert json.loads(result["trace_json"]) == expected["trace"], case["name"]


def test_trace_json_escapes_quotes_backslashes_and_control_chars():
    adapter = _load_adapter()
    trace = [{"rule": "R0", "hit": True, "detail": 'a"b\\c\nd\te'}]
    assert json.loads(adapter._trace_to_json(trace)) == trace


def test_trace_json_serializes_empty_trace():
    adapter = _load_adapter()
    assert adapter._trace_to_json([]) == "[]"


def test_extract_conflict_flag_from_json_and_code_fence():
    adapter = _load_adapter()
    assert adapter._extract_conflict_flag('{"has_conflict": 1}') == 1
    assert adapter._extract_conflict_flag('结论：\n```json\n{"has_conflict": 0}\n```') == 0
    assert adapter._extract_conflict_flag('"has_conflict": "1"') == 1
    assert adapter._extract_conflict_flag('"has_conflict": 10') is None
    assert adapter._extract_conflict_flag('has_conflict: 1') is None
    assert adapter._extract_conflict_flag(None) is None


def test_extract_conflict_flag_takes_last_occurrence():
    adapter = _load_adapter()
    assert adapter._extract_conflict_flag('"has_conflict": 0 ... "has_conflict": 1') == 1


def test_main_uses_llm_text_when_explicit_flag_absent():
    adapter = _load_adapter()
    payload = {
        "input": '{"has_conflict": 1}',
        "a_level": 4,
        "a_effective": "2008-12-01",
        "b_level": 4,
        "b_effective": "2018-06-01",
    }
    assert adapter.main(payload)["verdict"] == 2


def test_main_explicit_valid_flag_wins_over_llm_text():
    adapter = _load_adapter()
    payload = {
        "has_conflict": 0,
        "input": '{"has_conflict": 1}',
        "a_level": 4,
        "a_effective": "2008-12-01",
        "b_level": 4,
        "b_effective": "2018-06-01",
    }
    assert adapter.main(payload)["verdict"] == 3


def test_extract_conflict_flag_rejects_numeric_prefixes():
    adapter = _load_adapter()
    assert adapter._extract_conflict_flag('"has_conflict": 0.5') is None
    assert adapter._extract_conflict_flag('"has_conflict": 1e3') is None
    assert adapter._extract_conflict_flag('"has_conflict": "0.5"') is None
    assert adapter._extract_conflict_flag('"has_conflict": 10') is None
    assert adapter._extract_conflict_flag('"has_conflict": 1') == 1
    assert adapter._extract_conflict_flag('"has_conflict": "0"') == 0
    assert adapter._extract_conflict_flag('{"has_conflict": 1}') == 1

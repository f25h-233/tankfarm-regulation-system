import ast
import importlib.util
from pathlib import Path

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
    assert imported <= {"re", "datetime"}


def test_adapter_has_no_forbidden_calls():
    tree = ast.parse(ADAPTER_PATH.read_text(encoding="utf-8"))
    called = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            called.add(node.func.id)
    assert called.isdisjoint({"open", "exec", "eval", "compile", "__import__"})


def test_adapter_matches_engine_on_all_cases():
    adapter = _load_adapter()
    for case in CASES:
        assert (
            adapter.main(case["payload"])["verdict"]
            == arbitrate(case["payload"])["verdict"]
        ), case["name"]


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

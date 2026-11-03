import ast
import builtins
import socket
import sqlite3
from pathlib import Path

import arbiter.rules as rules
from tests.cases import CASES

ROOT = Path(__file__).resolve().parents[1]


def test_rules_source_imports_only_stdlib():
    source = (ROOT / "arbiter" / "rules.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= {"re", "datetime"}


def test_arbitrate_performs_no_io(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("规则引擎在调用期发生了 IO")

    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", boom)
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(sqlite3, "connect", boom)
    try:
        for case in CASES:
            result = rules.arbitrate(case["payload"])
            assert "verdict" in result
    finally:
        monkeypatch.setattr(builtins, "open", real_open)

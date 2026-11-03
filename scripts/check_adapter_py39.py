# -*- coding: utf-8 -*-
"""在 Python 3.9 解释器下跑生成物的全部对拍用例。

用法（必须用 3.9 解释器执行）：
    python3.9 scripts/check_adapter_py39.py
"""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.cases import CASES  # noqa: E402

ADAPTER_PATH = ROOT / "arbiter" / "agentarts_adapter.py"


def load_adapter():
    spec = importlib.util.spec_from_file_location(
        "agentarts_adapter_check", str(ADAPTER_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def to_flat(payload):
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


def main() -> int:
    adapter = load_adapter()
    failures = []
    for case in CASES:
        for shape, args in (("nested", case["payload"]), ("flat", to_flat(case["payload"]))):
            got = adapter.main(args)
            if got.get("verdict") != case["verdict"]:
                failures.append(
                    {
                        "case": case["name"],
                        "shape": shape,
                        "expected": case["verdict"],
                        "got": got,
                    }
                )
    print(
        json.dumps(
            {
                "python": sys.version.split()[0],
                "cases": len(CASES),
                "shapes": 2,
                "failures": failures,
            },
            ensure_ascii=True,
        )
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

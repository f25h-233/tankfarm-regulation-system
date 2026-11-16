# -*- coding: utf-8 -*-
"""M3 真实 HTTP 冒烟：health + 7 组真规程 by-ids + 缺 ID + 2 个内联规则。"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from smoke_http import (  # noqa: E402
    _by_ids_check,
    _case_check,
    _make_fetch,
    _safe_fetch,
)

from arbiter.m3_import import load_clauses, load_conflicts  # noqa: E402

CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
M3_PAIRS = load_conflicts(CONFLICTS, load_clauses(CLAUSES))

INLINE_CASES = [
    {
        "name": "inline:R1",
        "payload": {
            "has_conflict": 1,
            "clause_a": {"level": 4, "effective_date": "2022-10-01"},
            "clause_b": {"level": 5, "effective_date": "2016-06-01"},
        },
        "verdict": 1,
        "rule_id": "R1",
        "reason_contains": "上位法优先",
    },
    {
        "name": "inline:R2/R4",
        "payload": {
            "has_conflict": 1,
            "clause_a": {
                "level": 5,
                "effective_date": "2019-03-01",
                "scope": "通用",
            },
            "clause_b": {
                "level": 5,
                "effective_date": "2016-06-01",
                "scope": "海洋石油设施",
            },
        },
        "verdict": 0,
        "rule_id": "R2/R4",
        "reason_contains": "规则冲突",
    },
]


def run_checks(fetch):
    checks = []

    status, body = _safe_fetch(fetch, "GET", "/health", None)
    try:
        health = json.loads(body.decode("utf-8"))
    except Exception:
        health = {}
    checks.append(
        {
            "name": "health",
            "ok": status == 200 and health.get("status") == "ok",
            "detail": {"status": status},
        }
    )

    for pair in M3_PAIRS:
        checks.append(
            _by_ids_check(
                fetch,
                "m3:%s" % pair["pair_id"],
                {
                    "has_conflict": 1,
                    "clause_a_id": pair["clause_a_id"],
                    "clause_b_id": pair["clause_b_id"],
                },
                pair["expected_verdict"],
                pair["expected_rule"],
            )
        )

    checks.append(
        _by_ids_check(
            fetch,
            "m3:missing",
            {
                "has_conflict": 1,
                "clause_a_id": "c_gb_5_1_5",
                "clause_b_id": "missing-id",
            },
            0,
            "R0b",
        )
    )

    for case in INLINE_CASES:
        checks.append(_case_check(fetch, case))

    return checks


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="M3 真实 HTTP 冒烟")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    checks = run_checks(_make_fetch(args.base_url, args.timeout))
    failures = [check for check in checks if not check["ok"]]
    print(
        json.dumps(
            {
                "base_url": args.base_url,
                "checks": len(checks),
                "passed": len(checks) - len(failures),
                "failures": failures,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())

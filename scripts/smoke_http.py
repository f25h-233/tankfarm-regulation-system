# -*- coding: utf-8 -*-
"""真实 HTTP 冒烟：health / 六例 / 错误处理 / by-ids。"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from m2_cases import M2_CASES  # noqa: E402


def _make_fetch(base_url, timeout):
    def fetch(method, path, body_bytes=None):
        request = urllib.request.Request(
            base_url.rstrip("/") + path,
            data=body_bytes,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    return fetch


def _json_body(body_bytes):
    return json.loads(body_bytes.decode("utf-8"))


def _safe_fetch(fetch, method, path, body_bytes=None):
    try:
        return fetch(method, path, body_bytes)
    except Exception as error:
        return 0, json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")


def _case_check(fetch, case):
    payload = json.dumps(case["payload"], ensure_ascii=False).encode("utf-8")
    started = time.time()
    status, body = _safe_fetch(fetch, "POST", "/arbitrate", payload)
    elapsed_ms = round((time.time() - started) * 1000, 1)
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    ok = (
        status == 200
        and result.get("verdict") == case["verdict"]
        and result.get("rule_id") == case["rule_id"]
        and case["reason_contains"] in str(result.get("reason", ""))
    )
    return {
        "name": "arbitrate:%s" % case["name"],
        "ok": ok,
        "detail": {
            "status": status,
            "verdict": result.get("verdict"),
            "rule_id": result.get("rule_id"),
            "reason": result.get("reason"),
            "ms": elapsed_ms,
        },
    }


def _by_ids_check(fetch, name, payload, verdict, rule_id):
    started = time.time()
    status, body = _safe_fetch(
        fetch,
        "POST",
        "/arbitrate/by-ids",
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    )
    elapsed_ms = round((time.time() - started) * 1000, 1)
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    ok = status == 200 and result.get("verdict") == verdict and result.get("rule_id") == rule_id
    return {
        "name": name,
        "ok": ok,
        "detail": {
            "status": status,
            "verdict": result.get("verdict"),
            "rule_id": result.get("rule_id"),
            "ms": elapsed_ms,
        },
    }


def run_checks(fetch):
    checks = []

    status, body = _safe_fetch(fetch, "GET", "/health", None)
    try:
        health = _json_body(body)
    except Exception:
        health = {}
    checks.append(
        {
            "name": "health",
            "ok": status == 200 and health.get("status") == "ok",
            "detail": {"status": status},
        }
    )

    for case in M2_CASES:
        checks.append(_case_check(fetch, case))

    status, body = _safe_fetch(fetch, "POST", "/arbitrate", b"{not json")
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    checks.append(
        {
            "name": "malformed-json",
            "ok": status == 200 and result.get("verdict") == 0,
            "detail": {"status": status, "verdict": result.get("verdict")},
        }
    )

    status, body = _safe_fetch(fetch, "POST", "/arbitrate", b"")
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    checks.append(
        {
            "name": "empty-body",
            "ok": status == 200 and result.get("verdict") == 0,
            "detail": {"status": status, "verdict": result.get("verdict")},
        }
    )

    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:R2",
            {"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "demo-c2"},
            2,
            "R2",
        )
    )
    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:R4",
            {"has_conflict": 1, "clause_a_id": "demo-c10", "clause_b_id": "demo-c11"},
            1,
            "R4",
        )
    )
    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:R2/R4",
            {"has_conflict": 1, "clause_a_id": "demo-c8", "clause_b_id": "demo-c9"},
            0,
            "R2/R4",
        )
    )
    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:missing",
            {"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "missing-id"},
            0,
            "R0b",
        )
    )
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser()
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

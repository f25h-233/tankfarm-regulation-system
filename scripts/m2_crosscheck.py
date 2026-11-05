# -*- coding: utf-8 -*-
"""M2 六例对拍：引擎 / 适配器（嵌套+扁平）/ 可选 HTTP，并写证据表。"""

import argparse
import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from arbiter.rules import arbitrate  # noqa: E402
from m2_cases import M2_CASES  # noqa: E402

ADAPTER_PATH = ROOT / "arbiter" / "agentarts_adapter.py"


def load_adapter():
    spec = importlib.util.spec_from_file_location("m2_crosscheck_adapter", str(ADAPTER_PATH))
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


def _post_json(base_url, payload, timeout=10.0):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + "/arbitrate",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _matches(case, result):
    return (
        result.get("verdict") == case["verdict"]
        and result.get("rule_id") == case["rule_id"]
        and case["reason_contains"] in str(result.get("reason", ""))
    )


def collect(base_url=None, adapter=None, timeout=10.0):
    adapter = adapter or load_adapter()
    rows = []
    for case in M2_CASES:
        engine = arbitrate(case["payload"])
        nested = adapter.main(case["payload"])
        flat = adapter.main(to_flat(case["payload"]))
        http = _post_json(base_url, case["payload"], timeout) if base_url else None
        results = [engine, nested, flat]
        if http is not None:
            results.append(http)
        rows.append(
            {
                "name": case["name"],
                "expected": {"verdict": case["verdict"], "rule_id": case["rule_id"]},
                "engine": engine,
                "nested": nested,
                "flat": flat,
                "http": http,
                "match": all(_matches(case, result) for result in results),
            }
        )
    return rows


def render_markdown(rows):
    lines = [
        "# M2 六例对拍证据",
        "",
        "> 由 `scripts/m2_crosscheck.py` 生成；`--base-url` 为空时 HTTP 列为「未测」。",
        "",
        "| # | 用例 | 期望（verdict / rule） | 引擎 | 适配器·嵌套 | 适配器·扁平 | HTTP | 结论 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for index, row in enumerate(rows, 1):
        http_verdict = row["http"]["verdict"] if row["http"] else "未测"
        lines.append(
            "| %d | %s | %s / %s | %s | %s | %s | %s | %s |"
            % (
                index,
                row["name"],
                row["expected"]["verdict"],
                row["expected"]["rule_id"],
                row["engine"]["verdict"],
                row["nested"]["verdict"],
                row["flat"]["verdict"],
                http_verdict,
                "✅" if row["match"] else "❌",
            )
        )
    lines.extend(["", "## 判定依据（引擎 reason 与 trace）", ""])
    for row in rows:
        trace = " → ".join(entry["rule"] for entry in row["engine"]["trace"])
        lines.append(
            "- **%s**：`%s`；rule=`%s`；reason=%s"
            % (
                row["name"],
                trace,
                row["engine"]["rule_id"],
                row["engine"]["reason"],
            )
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--out", default=str(ROOT / "docs" / "m2-evidence.md"))
    parser.add_argument("--json-out", default=str(ROOT / "docs" / "m2-evidence.json"))
    args = parser.parse_args(argv)

    rows = collect(args.base_url, timeout=args.timeout)
    Path(args.out).write_text(render_markdown(rows), encoding="utf-8", newline="\n")
    Path(args.json_out).write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    failures = [row for row in rows if not row["match"]]
    print(json.dumps({"cases": len(rows), "failures": len(failures), "http": bool(args.base_url)}, ensure_ascii=True))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

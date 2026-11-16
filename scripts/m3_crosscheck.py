# -*- coding: utf-8 -*-
"""M3 七组真规程对拍（by-ids 口径），生成证据表。"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from arbiter.api import _arbitrate_by_ids  # noqa: E402
from arbiter.db import create_session_factory, init_db, make_engine  # noqa: E402
from arbiter.m3_import import (  # noqa: E402
    import_m3,
    load_clauses,
    load_conflicts,
    load_documents,
)

DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"
DOC_SHORT = {
    "gb30871_2022": "GB 30871-2022",
    "sy6303_2016": "SY 6303-2016",
    "syt6444_2018": "SY/T 6444-2018",
}


def build_session():
    engine = make_engine("sqlite://")
    init_db(engine)
    session = create_session_factory(engine)()
    documents = load_documents(DOCS)
    clauses = load_clauses(CLAUSES)
    import_m3(session, documents, clauses)
    conflicts = load_conflicts(CONFLICTS, clauses)
    by_id = {row["id"]: row for row in clauses}
    return session, conflicts, by_id


def _post_by_ids(base_url, pair, timeout=10.0):
    payload = {
        "has_conflict": 1,
        "clause_a_id": pair["clause_a_id"],
        "clause_b_id": pair["clause_b_id"],
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/arbitrate/by-ids",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _expert_label(note):
    head = note.split("；", 1)[0]
    if "=" not in head:
        return "—"
    value = head.split("=", 1)[1].split("/", 1)[0].strip()
    return value or "—"


def _label(by_id, clause_id):
    clause = by_id[clause_id]
    doc = DOC_SHORT.get(clause["document_id"], clause["document_id"])
    return "%s %s" % (doc, clause["clause_no"])


def _matches(pair, result):
    return (
        result.get("verdict") == pair["expected_verdict"]
        and result.get("rule_id") == pair["expected_rule"]
    )


def collect(base_url=None, timeout=10.0):
    session, conflicts, by_id = build_session()
    try:
        rows = []
        for pair in conflicts:
            payload = {
                "has_conflict": 1,
                "clause_a_id": pair["clause_a_id"],
                "clause_b_id": pair["clause_b_id"],
            }
            engine = _arbitrate_by_ids(payload, session)
            http = _post_by_ids(base_url, pair, timeout) if base_url else None
            matched = _matches(pair, engine)
            if http is not None:
                matched = matched and _matches(pair, http)
            rows.append(
                {
                    "pair_id": pair["pair_id"],
                    "clause_a": _label(by_id, pair["clause_a_id"]),
                    "clause_b": _label(by_id, pair["clause_b_id"]),
                    "expected": {
                        "verdict": pair["expected_verdict"],
                        "rule_id": pair["expected_rule"],
                    },
                    "engine": engine,
                    "http": http,
                    "expert": _expert_label(pair["note"]),
                    "note": pair["note"],
                    "match": matched,
                }
            )
        return rows
    finally:
        session.close()


def render_markdown(rows):
    lines = [
        "# M3 七组真规程对拍证据",
        "",
        "> 由 `scripts/m3_crosscheck.py` 生成；数据源 `docs/m3-*.csv`。"
        "`--base-url` 为空时 HTTP 列为「未测」。",
        "",
        "| # | 组 | 甲 · 条款 | 乙 · 条款 | 期望（verdict / rule） | 引擎（verdict / rule） | 学姐现场判断 | HTTP | 结论 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for index, row in enumerate(rows, 1):
        http_value = (
            "%s / %s" % (row["http"]["verdict"], row["http"]["rule_id"])
            if row["http"]
            else "未测"
        )
        lines.append(
            "| %d | %s | %s | %s | %s / %s | %s / %s | %s | %s | %s |"
            % (
                index,
                row["pair_id"],
                row["clause_a"],
                row["clause_b"],
                row["expected"]["verdict"],
                row["expected"]["rule_id"],
                row["engine"]["verdict"],
                row["engine"]["rule_id"],
                row["expert"],
                http_value,
                "✅" if row["match"] else "❌",
            )
        )
    lines.extend(["", "## 判定依据（引擎 reason 与 trace）", ""])
    for row in rows:
        trace = " → ".join(entry["rule"] for entry in row["engine"]["trace"])
        lines.append(
            "- **%s**：`%s`；rule=`%s`；reason=%s"
            % (
                row["pair_id"],
                trace,
                row["engine"]["rule_id"],
                row["engine"]["reason"],
            )
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="M3 七组真规程对拍")
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--out", default=str(ROOT / "docs" / "m3-evidence.md"))
    parser.add_argument(
        "--json-out", default=str(ROOT / "docs" / "m3-evidence.json")
    )
    args = parser.parse_args(argv)

    rows = collect(args.base_url, timeout=args.timeout)
    Path(args.out).write_text(render_markdown(rows), encoding="utf-8", newline="\n")
    Path(args.json_out).write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    failures = [row for row in rows if not row["match"]]
    print(
        json.dumps(
            {
                "pairs": len(rows),
                "failures": len(failures),
                "http": bool(args.base_url),
            },
            ensure_ascii=True,
        )
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

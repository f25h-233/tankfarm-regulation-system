# -*- coding: utf-8 -*-
"""Build a minimal AgentArts HTTP workflow from an exported workflow JSONL.

Input: an exported workflow that already contains an Http node (even unconfigured).
Output: Start -> Http -> [format Code] -> SetVariable -> Aggregation -> End.
The raw mode exposes the HTTP JSON body; --format adds a zero-import Code node
that turns the body into a human-readable Chinese answer.

Usage:
    python scripts/build_http_workflow.py \
        --input integrations/agentarts/workflow_TEST_20261107154823.jsonl \
        --output integrations/agentarts/workflow_HTTP_by_ids_20261107.jsonl \
        --endpoint https://xxxx.pinggy.net
"""

import argparse
import json
import uuid
from pathlib import Path

DEFAULT_BODY = json.dumps(
    {
        "has_conflict": 1,
        "clause_a_id": "demo-c1",
        "clause_b_id": "demo-c2",
    },
    ensure_ascii=False,
)

FORMATTER_CODE = '''# -*- coding: utf-8 -*-
# AgentArts 代码节点：把 /arbitrate 的 JSON body 转成中文结论。
# 零 import，Python 3.9。


def _is_ws(ch):
    return ch == " " or ch == chr(9) or ch == chr(10) or ch == chr(13)


def _skip_ws(text, pos):
    while pos < len(text) and _is_ws(text[pos]):
        pos += 1
    return pos


def _parse_string(text, pos):
    if pos >= len(text) or text[pos] != chr(34):
        return None, pos
    pos += 1
    out = []
    while pos < len(text):
        ch = text[pos]
        if ch == chr(34):
            return "".join(out), pos + 1
        if ch == chr(92):
            pos += 1
            if pos >= len(text):
                return None, pos
            esc = text[pos]
            if esc == "n":
                out.append(chr(10))
            elif esc == "r":
                out.append(chr(13))
            elif esc == "t":
                out.append(chr(9))
            elif esc == "u":
                hex4 = text[pos + 1:pos + 5]
                try:
                    out.append(chr(int(hex4, 16)))
                except Exception:
                    return None, pos
                pos += 4
            else:
                out.append(esc)
            pos += 1
            continue
        out.append(ch)
        pos += 1
    return None, pos


def _find_key(text, key):
    needle = chr(34) + key + chr(34)
    index = text.find(needle)
    while index != -1:
        pos = _skip_ws(text, index + len(needle))
        if pos < len(text) and text[pos] == ":":
            return _skip_ws(text, pos + 1)
        index = text.find(needle, index + 1)
    return -1


def _field_string(text, key):
    pos = _find_key(text, key)
    if pos < 0:
        return None
    value, _end = _parse_string(text, pos)
    return value


def _field_int(text, key):
    pos = _find_key(text, key)
    if pos < 0:
        return None
    start = pos
    if pos < len(text) and text[pos] == "-":
        pos += 1
    while pos < len(text) and text[pos] >= "0" and text[pos] <= "9":
        pos += 1
    if pos == start:
        return None
    try:
        return int(text[start:pos])
    except Exception:
        return None


def main(args):
    body = args.get("input") if isinstance(args, dict) else None
    if not isinstance(body, str) or not body:
        return {
            "answer": "弃权，转人工：HTTP 响应不可用",
            "verdict": 0,
            "rule_id": "R0b",
            "reason": "HTTP 响应不可用",
        }
    verdict = _field_int(body, "verdict")
    rule_id = _field_string(body, "rule_id") or ""
    reason = _field_string(body, "reason") or ""
    if verdict == 1:
        prefix = "A 优先"
    elif verdict == 2:
        prefix = "B 优先"
    elif verdict == 3:
        prefix = "无冲突"
    elif verdict == 0:
        prefix = "弃权，转人工"
    else:
        prefix = "无法判定"
    if rule_id:
        answer = "%s（规则 %s）：%s" % (prefix, rule_id, reason)
    else:
        answer = "%s：%s" % (prefix, reason)
    return {
        "answer": answer,
        "verdict": int(verdict) if verdict is not None else 0,
        "rule_id": rule_id,
        "reason": reason,
    }
'''


def load_workflow(path):
    lines = [
        line
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    resources = [json.loads(line) for line in lines]
    workflow = next(
        item for item in resources if item.get("resource_type") == "workflow"
    )
    return resources, workflow


def _node_by_type(workflow, type_name):
    return next(node for node in workflow["dsl"]["nodes"] if node["type"] == type_name)


def _wire_answer_chain(workflow, source_id, source_var, source_kind):
    """source -> 变量赋值(memory.answer) -> 变量聚合 -> End."""
    dsl = workflow["dsl"]
    set_var = next(
        node
        for node in dsl["nodes"]
        if node["type"] == "SetVariable" and node.get("name") == "变量赋值"
    )
    agg = next(node for node in dsl["nodes"] if node["type"] == "Aggregation")
    end = next(node for node in dsl["nodes"] if node["type"] == "End")

    settings = set_var.get("configs", {}).get("settings", [])
    if settings:
        settings[0]["right"] = {
            "type": "string",
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": source_id,
                    "ref_var_name": source_var,
                    "source": source_kind,
                },
                "hint": "",
            },
        }

    for item in end.get("inputs", []):
        if item.get("name") == "answer":
            item["value"]["content"] = {
                "ref_node_id": agg["id"],
                "ref_var_name": "group1",
                "source": "user",
            }
    for item in end.get("outputs", []):
        if item.get("name") == "answer":
            item["value"]["content"] = {
                "ref_node_id": agg["id"],
                "ref_var_name": "group1",
                "source": "user",
            }
    return set_var, agg, end


def _build_formatter_node(workflow, http):
    code = deep_copy(_node_by_type(workflow, "Code"))
    code["id"] = "node_format_http"
    code["name"] = "格式化"
    code["inputs"] = [
        {
            "name": "input",
            "type": "string",
            "description": "HTTP 响应 body",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": http["id"],
                    "ref_var_name": "body",
                    "source": "system",
                },
                "hint": "",
            },
        }
    ]
    code["outputs"] = [
        {
            "name": "answer",
            "type": "string",
            "description": "给用户的中文结论",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {"default": "", "type": "generated", "hint": ""},
        },
        {
            "name": "verdict",
            "type": "integer",
            "description": "规则引擎结论",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {"default": "", "type": "generated", "hint": ""},
        },
        {
            "name": "rule_id",
            "type": "string",
            "description": "命中的规则 ID",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {"default": "", "type": "generated", "hint": ""},
        },
        {
            "name": "reason",
            "type": "string",
            "description": "引擎判定依据",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {"default": "", "type": "generated", "hint": ""},
        },
    ]
    code["configs"]["code"] = FORMATTER_CODE
    return code


def deep_copy(value):
    return json.loads(json.dumps(value))


def build_http_workflow(
    workflow,
    endpoint,
    path="/arbitrate/by-ids",
    body=None,
    name="TEST_HTTP_by_ids",
    new_id=None,
    format_output=False,
):
    dsl = workflow["dsl"]
    start = _node_by_type(workflow, "Start")
    http = _node_by_type(workflow, "Http")

    old_id = dsl.get("id") or workflow.get("resource_id")
    new_id = new_id or str(uuid.uuid4())
    if old_id:
        for key in ("dsl_path", "ir_path"):
            value = workflow.get("metadata", {}).get(key)
            if isinstance(value, str) and old_id in value:
                workflow["metadata"][key] = value.replace(old_id, new_id)
    workflow["resource_id"] = new_id
    workflow["metadata"]["id"] = new_id
    workflow["metadata"]["name"] = name
    workflow["metadata"]["code"] = name
    workflow["resource_name"] = name
    dsl["id"] = new_id
    dsl["name"] = name
    dsl["description"] = "Minimal HTTP by-ids workflow (M2 MG-3b)"

    http["configs"]["endpoint"] = endpoint
    http["configs"]["path"] = path
    http["configs"]["method"] = "POST"
    http["configs"]["request_type"] = "JSON"
    http["configs"]["request_body"] = body or DEFAULT_BODY
    http["configs"]["auth_info"] = {}
    http["configs"]["exception_enable"] = False
    http["configs"]["exception_suppression"] = '{"body":"","status_code":0,"headers":""}'

    kept_inputs = []
    for item in http.get("inputs", []):
        if item.get("name") in ("query", "headers"):
            item["schema"] = []
            kept_inputs.append(item)
    http["inputs"] = kept_inputs

    formatter = None
    if format_output:
        formatter = _build_formatter_node(workflow, http)
        source_id, source_var, source_kind = formatter["id"], "answer", "user"
        nodes = [start, http, formatter]
    else:
        source_id, source_var, source_kind = http["id"], "body", "system"
        nodes = [start, http]

    set_var, agg, end = _wire_answer_chain(
        workflow, source_id, source_var, source_kind
    )
    nodes.extend([set_var, agg, end])
    dsl["nodes"] = nodes
    dsl["edges"] = [
        {"source": start["id"], "exception_branch": False, "target": http["id"]},
    ]
    if formatter is not None:
        dsl["edges"].append(
            {
                "source": http["id"],
                "exception_branch": False,
                "target": formatter["id"],
            }
        )
        dsl["edges"].append(
            {
                "source": formatter["id"],
                "exception_branch": False,
                "target": set_var["id"],
            }
        )
    else:
        dsl["edges"].append(
            {
                "source": http["id"],
                "exception_branch": False,
                "target": set_var["id"],
            }
        )
    dsl["edges"].extend(
        [
            {
                "source": set_var["id"],
                "exception_branch": False,
                "target": agg["id"],
            },
            {
                "source": agg["id"],
                "exception_branch": False,
                "target": end["id"],
            },
        ]
    )

    positions = [(-500, 0), (-200, 0)]
    if formatter is not None:
        positions.append((50, 0))
    positions.extend([(300, 0), (550, 0), (800, 0)])
    dsl["layouts"] = {
        node["id"]: {"x": positions[index][0], "y": positions[index][1]}
        for index, node in enumerate(dsl["nodes"])
    }
    dsl["configs"]["memory"] = [
        entry
        for entry in dsl["configs"].get("memory", [])
        if entry.get("name") == "answer"
    ]
    return workflow


def validate(workflow, format_output=False):
    dsl = workflow["dsl"]
    nodes = dsl["nodes"]
    expected_types = ["Start", "Http"]
    if format_output:
        expected_types.append("Code")
    expected_types.extend(["SetVariable", "Aggregation", "End"])
    assert [node["type"] for node in nodes] == expected_types
    ids = {node["id"] for node in nodes}
    http = next(node for node in nodes if node["type"] == "Http")
    set_var = next(node for node in nodes if node["type"] == "SetVariable")
    agg = next(node for node in nodes if node["type"] == "Aggregation")
    end = next(node for node in nodes if node["type"] == "End")
    assert http["configs"]["endpoint"].startswith("http")
    assert http["configs"]["path"].startswith("/")
    assert http["configs"]["method"] == "POST"
    parsed_body = json.loads(http["configs"]["request_body"])
    assert isinstance(parsed_body, dict) and parsed_body
    assert [item["name"] for item in http["inputs"]] == ["query", "headers"]

    def walk(value):
        if isinstance(value, dict):
            if value.get("type") == "ref":
                content = value.get("content", {})
                node_id = content.get("ref_node_id")
                if node_id:
                    assert node_id in ids, "dangling ref: %r" % node_id
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(dsl)
    assert {entry["name"] for entry in dsl["configs"]["memory"]} == {"answer"}

    settings = set_var["configs"]["settings"]
    assert settings
    right = settings[0]["right"]["value"]["content"]
    if format_output:
        code = next(node for node in nodes if node["type"] == "Code")
        code_input = code["inputs"][0]["value"]["content"]
        assert code_input == {
            "ref_node_id": http["id"],
            "ref_var_name": "body",
            "source": "system",
        }
        assert [item["name"] for item in code["outputs"]] == [
            "answer",
            "verdict",
            "rule_id",
            "reason",
        ]
        assert right == {
            "ref_node_id": code["id"],
            "ref_var_name": "answer",
            "source": "user",
        }
    else:
        assert right == {
            "ref_node_id": http["id"],
            "ref_var_name": "body",
            "source": "system",
        }
    left = settings[0]["left"]["value"]["content"]
    assert left["ref_var_name"] == "memory.answer"
    agg_refs = [item["value"]["content"] for item in agg["inputs"]]
    assert any(ref["ref_var_name"] == "memory.answer" for ref in agg_refs)

    answer = next(item for item in end["inputs"] if item["name"] == "answer")
    assert answer["value"]["content"] == {
        "ref_node_id": agg["id"],
        "ref_var_name": "group1",
        "source": "user",
    }
    edge_pairs = [(edge["source"], edge["target"]) for edge in dsl["edges"]]
    expected_edges = [(nodes[0]["id"], http["id"])]
    if format_output:
        code = next(node for node in nodes if node["type"] == "Code")
        expected_edges.append((http["id"], code["id"]))
        expected_edges.append((code["id"], set_var["id"]))
    else:
        expected_edges.append((http["id"], set_var["id"]))
    expected_edges.extend(
        [
            (set_var["id"], agg["id"]),
            (agg["id"], end["id"]),
        ]
    )
    assert edge_pairs == expected_edges
    return True


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--path", default="/arbitrate/by-ids")
    parser.add_argument("--body", default=DEFAULT_BODY)
    parser.add_argument("--name", default=None)
    parser.add_argument("--id", default=None)
    parser.add_argument("--format", action="store_true")
    args = parser.parse_args(argv)

    name = args.name or (
        "TEST_HTTP_by_ids_fmt" if args.format else "TEST_HTTP_by_ids"
    )
    resources, workflow = load_workflow(args.input)
    build_http_workflow(
        workflow,
        args.endpoint,
        args.path,
        args.body,
        name,
        args.id,
        format_output=args.format,
    )
    validate(workflow, format_output=args.format)

    output = Path(args.output)
    output.write_text(
        "\n".join(
            json.dumps(item, ensure_ascii=False, separators=(",", ":"))
            for item in resources
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("wrote %s" % output)
    print("workflow_id: %s" % workflow["resource_id"])
    print("endpoint: %s" % workflow["dsl"]["nodes"][1]["configs"]["endpoint"])
    print("format: %s" % bool(args.format))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

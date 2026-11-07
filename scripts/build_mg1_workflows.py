# -*- coding: utf-8 -*-
"""Generate six MG-1 AgentArts workflows with debug info in the final answer.

Each variant:
- has the six MG-1 memory values pre-filled as defaults;
- removes the decorative LLM node (Start -> Code);
- adds a zero-import formatter Code node after the arbitration Code node;
- End.answer = "verdict=... | rule_id=... / 理由 / 依据链".

Usage:
    python scripts/build_mg1_workflows.py \
        --input integrations/agentarts/workflow_TEST_fixed_20261104.jsonl \
        --out-dir integrations/agentarts
"""

import argparse
import json
import uuid
from pathlib import Path

FORMATTER_CODE = '''# -*- coding: utf-8 -*-
# AgentArts 代码节点：把仲裁结果拼成带调试信息的最终答案。
# 零 import，Python 3.9。


def main(args):
    if not isinstance(args, dict):
        return {"answer": "verdict=None | rule_id=\\n理由：\\n依据链："}
    verdict = args.get("verdict")
    reason = args.get("reason", "")
    rule_id = args.get("rule_id", "")
    trace_json = args.get("trace_json", "")
    answer = "verdict=%s | rule_id=%s\\n理由：%s\\n依据链：%s" % (
        verdict,
        rule_id,
        reason,
        trace_json,
    )
    return {"answer": answer}
'''

MG1_CASES = [
    {
        "name": "TEST_MG1_R2",
        "slug": "R2",
        "memory": {
            "has_conflict": 1,
            "a_level": 4,
            "a_effective": "2008-12-01",
            "a_scope": "通用",
            "b_level": 4,
            "b_effective": "2018-06-01",
            "b_scope": "通用",
        },
        "verdict": 2,
        "rule_id": "R2",
    },
    {
        "name": "TEST_MG1_R4",
        "slug": "R4",
        "memory": {
            "has_conflict": 1,
            "a_level": 4,
            "a_effective": "2018-01-01",
            "a_scope": "石油化工,动火作业",
            "b_level": 4,
            "b_effective": "2018-01-01",
            "b_scope": "通用",
        },
        "verdict": 1,
        "rule_id": "R4",
    },
    {
        "name": "TEST_MG1_R2R4",
        "slug": "R2R4",
        "memory": {
            "has_conflict": 1,
            "a_level": 4,
            "a_effective": "2015-01-01",
            "a_scope": "石油化工,动火作业",
            "b_level": 4,
            "b_effective": "2018-01-01",
            "b_scope": "通用",
        },
        "verdict": 0,
        "rule_id": "R2/R4",
    },
    {
        "name": "TEST_MG1_R0",
        "slug": "R0",
        "memory": {
            "has_conflict": 0,
            "a_level": 4,
            "a_effective": "2018-01-01",
            "a_scope": "通用",
            "b_level": 4,
            "b_effective": "2008-01-01",
            "b_scope": "通用",
        },
        "verdict": 3,
        "rule_id": "R0",
    },
    {
        "name": "TEST_MG1_R0b",
        "slug": "R0b",
        "memory": {
            "has_conflict": 1,
            "a_level": 99,
            "a_effective": "2018-01-01",
            "a_scope": "通用",
            "b_level": 4,
            "b_effective": "2018-01-01",
            "b_scope": "通用",
        },
        "verdict": 0,
        "rule_id": "R0b",
    },
    {
        "name": "TEST_MG1_R3",
        "slug": "R3",
        "memory": {
            "has_conflict": 1,
            "a_level": 4,
            "a_effective": "2018-01-01",
            "a_scope": "通用",
            "b_level": 4,
            "b_effective": "2018-01-01",
            "b_scope": "通用",
        },
        "verdict": 0,
        "rule_id": "R3",
    },
]


def deep_copy(value):
    return json.loads(json.dumps(value))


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


def _node_by_id(workflow, node_id):
    return next(node for node in workflow["dsl"]["nodes"] if node["id"] == node_id)


def _build_formatter(code_node):
    formatter = deep_copy(code_node)
    formatter["id"] = "node_mg1_format"
    formatter["name"] = "调试输出"
    formatter["inputs"] = [
        {
            "name": "verdict",
            "type": "integer",
            "description": "规则引擎结论",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": code_node["id"],
                    "ref_var_name": "verdict",
                    "source": "user",
                },
                "hint": "",
            },
        },
        {
            "name": "reason",
            "type": "string",
            "description": "判定依据",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": code_node["id"],
                    "ref_var_name": "reason",
                    "source": "user",
                },
                "hint": "",
            },
        },
        {
            "name": "rule_id",
            "type": "string",
            "description": "命中的规则 ID",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": code_node["id"],
                    "ref_var_name": "rule_id",
                    "source": "user",
                },
                "hint": "",
            },
        },
        {
            "name": "trace_json",
            "type": "string",
            "description": "规则求值链",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": code_node["id"],
                    "ref_var_name": "trace_json",
                    "source": "user",
                },
                "hint": "",
            },
        },
    ]
    formatter["outputs"] = [
        {
            "name": "answer",
            "type": "string",
            "description": "带调试信息的最终答案",
            "required": True,
            "source": "user",
            "reflection": False,
            "value": {"default": "", "type": "generated", "hint": ""},
        }
    ]
    formatter["configs"]["code"] = FORMATTER_CODE
    return formatter


def build_variant(workflow, case):
    dsl = workflow["dsl"]
    old_id = dsl.get("id") or workflow.get("resource_id")
    new_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "arbiter:" + case["name"]))
    if old_id:
        for key in ("dsl_path", "ir_path"):
            value = workflow.get("metadata", {}).get(key)
            if isinstance(value, str) and old_id in value:
                workflow["metadata"][key] = value.replace(old_id, new_id)
    workflow["resource_id"] = new_id
    workflow["metadata"]["id"] = new_id
    workflow["metadata"]["name"] = case["name"]
    workflow["metadata"]["code"] = case["name"]
    workflow["resource_name"] = case["name"]
    dsl["id"] = new_id
    dsl["name"] = case["name"]
    dsl["description"] = "MG-1 %s (debug answer baked in)" % case["slug"]

    start = _node_by_type(workflow, "Start")
    code = _node_by_type(workflow, "Code")
    branch = _node_by_type(workflow, "Branch")
    agg = _node_by_type(workflow, "Aggregation")
    end = _node_by_type(workflow, "End")
    set_var_if = _node_by_id(workflow, "node_1793594445424")
    set_var_else = _node_by_id(workflow, "node_1793594433376")
    formatter = _build_formatter(code)

    by_name = {entry["name"]: entry for entry in dsl["configs"]["memory"]}
    for key, value in case["memory"].items():
        by_name[key]["value"]["default"] = value

    for node in (set_var_if, set_var_else):
        node["configs"]["settings"][0]["right"] = {
            "type": "string",
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": formatter["id"],
                    "ref_var_name": "answer",
                    "source": "user",
                },
                "hint": "",
            },
        }

    dsl["nodes"] = [
        start,
        code,
        formatter,
        branch,
        set_var_else,
        set_var_if,
        agg,
        end,
    ]
    dsl["edges"] = [
        {"source": start["id"], "exception_branch": False, "target": code["id"]},
        {"source": code["id"], "exception_branch": False, "target": formatter["id"]},
        {"source": formatter["id"], "exception_branch": False, "target": branch["id"]},
        {
            "source": branch["id"],
            "exception_branch": False,
            "target": set_var_if["id"],
            "branch": "if",
        },
        {
            "source": branch["id"],
            "exception_branch": False,
            "target": set_var_else["id"],
            "branch": "elseIf-1",
        },
        {
            "source": branch["id"],
            "exception_branch": False,
            "target": end["id"],
            "branch": "default",
        },
        {
            "source": set_var_else["id"],
            "exception_branch": False,
            "target": agg["id"],
        },
        {
            "source": set_var_if["id"],
            "exception_branch": False,
            "target": agg["id"],
        },
        {"source": agg["id"], "exception_branch": False, "target": end["id"]},
    ]
    positions = [
        (-700, 0),
        (-400, 0),
        (-100, 0),
        (200, 0),
        (-100, 250),
        (200, 250),
        (500, 250),
        (800, 250),
    ]
    dsl["layouts"] = {
        node["id"]: {"x": positions[index][0], "y": positions[index][1]}
        for index, node in enumerate(dsl["nodes"])
    }
    return workflow


def validate(workflow, case):
    dsl = workflow["dsl"]
    nodes = dsl["nodes"]
    assert [node["type"] for node in nodes] == [
        "Start",
        "Code",
        "Code",
        "Branch",
        "SetVariable",
        "SetVariable",
        "Aggregation",
        "End",
    ]
    assert all(node["type"] != "LLM" for node in nodes)
    ids = {node["id"] for node in nodes}
    code = nodes[1]
    formatter = nodes[2]
    set_var_if = _node_by_id(workflow, "node_1793594445424")
    set_var_else = _node_by_id(workflow, "node_1793594433376")
    end = nodes[7]
    assert formatter["id"] == "node_mg1_format"
    assert [item["name"] for item in formatter["inputs"]] == [
        "verdict",
        "reason",
        "rule_id",
        "trace_json",
    ]
    for item in formatter["inputs"]:
        content = item["value"]["content"]
        assert content["ref_node_id"] == code["id"]
        assert content["ref_var_name"] == item["name"]
        assert content["source"] == "user"
    assert [item["name"] for item in formatter["outputs"]] == ["answer"]

    for node in (set_var_if, set_var_else):
        right = node["configs"]["settings"][0]["right"]["value"]["content"]
        assert right == {
            "ref_node_id": formatter["id"],
            "ref_var_name": "answer",
            "source": "user",
        }
    right = set_var_else["configs"]["settings"][0]["right"]["value"]["content"]
    assert right == {
        "ref_node_id": formatter["id"],
        "ref_var_name": "answer",
        "source": "user",
    }

    by_name = {entry["name"]: entry for entry in dsl["configs"]["memory"]}
    for key, value in case["memory"].items():
        assert by_name[key]["value"]["default"] == value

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
    answer = next(item for item in end["inputs"] if item["name"] == "answer")
    assert answer["value"]["content"] == {
        "ref_node_id": "node_1793594437152",
        "ref_var_name": "group1",
        "source": "user",
    }
    edge_pairs = [(edge["source"], edge["target"]) for edge in dsl["edges"]]
    assert edge_pairs == [
        (nodes[0]["id"], code["id"]),
        (code["id"], formatter["id"]),
        (formatter["id"], nodes[3]["id"]),
        (nodes[3]["id"], set_var_if["id"]),
        (nodes[3]["id"], set_var_else["id"]),
        (nodes[3]["id"], end["id"]),
        (set_var_else["id"], nodes[6]["id"]),
        (set_var_if["id"], nodes[6]["id"]),
        (nodes[6]["id"], end["id"]),
    ]
    return True


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--date", default="20261107")
    args = parser.parse_args(argv)

    base_resources, _base_workflow = load_workflow(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for case in MG1_CASES:
        resources = deep_copy(base_resources)
        workflow = next(
            item for item in resources if item.get("resource_type") == "workflow"
        )
        build_variant(workflow, case)
        validate(workflow, case)
        output = out_dir / ("workflow_MG1_%s_%s.jsonl" % (case["slug"], args.date))
        output.write_text(
            "\n".join(
                json.dumps(item, ensure_ascii=False, separators=(",", ":"))
                for item in resources
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        written.append(output)
    for path in written:
        print("wrote %s" % path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

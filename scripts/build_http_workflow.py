# -*- coding: utf-8 -*-
"""Build a minimal AgentArts HTTP workflow from an exported workflow JSONL.

Input: an exported workflow that already contains an Http node (even unconfigured).
Output: a minimal Start -> Http -> End workflow that calls /arbitrate/by-ids.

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


def _wire_answer_chain(workflow, http):
    """HTTP.body -> 变量赋值(memory.answer) -> 变量聚合 -> End.

    这是现有 A 路线已经验证过的答案链路；HTTP.body 是 system 输出，
    所以 SetVariable 的 right 引用必须是 source="system"。
    """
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
                    "ref_node_id": http["id"],
                    "ref_var_name": "body",
                    "source": "system",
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


def build_http_workflow(
    workflow,
    endpoint,
    path="/arbitrate/by-ids",
    body=None,
    name="TEST_HTTP_by_ids",
    new_id=None,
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

    set_var, agg, end = _wire_answer_chain(workflow, http)

    dsl["nodes"] = [start, http, set_var, agg, end]
    dsl["edges"] = [
        {"source": start["id"], "exception_branch": False, "target": http["id"]},
        {"source": http["id"], "exception_branch": False, "target": set_var["id"]},
        {"source": set_var["id"], "exception_branch": False, "target": agg["id"]},
        {"source": agg["id"], "exception_branch": False, "target": end["id"]},
    ]
    dsl["layouts"] = {
        start["id"]: {"x": -500, "y": 0},
        http["id"]: {"x": -200, "y": 0},
        set_var["id"]: {"x": 150, "y": 0},
        agg["id"]: {"x": 450, "y": 0},
        end["id"]: {"x": 750, "y": 0},
    }
    dsl["configs"]["memory"] = [
        entry for entry in dsl["configs"].get("memory", []) if entry.get("name") == "answer"
    ]
    return workflow


def validate(workflow):
    dsl = workflow["dsl"]
    nodes = dsl["nodes"]
    assert [node["type"] for node in nodes] == [
        "Start",
        "Http",
        "SetVariable",
        "Aggregation",
        "End",
    ]
    ids = {node["id"] for node in nodes}
    http = nodes[1]
    set_var = nodes[2]
    agg = nodes[3]
    end = nodes[4]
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
    assert edge_pairs == [
        (nodes[0]["id"], http["id"]),
        (http["id"], set_var["id"]),
        (set_var["id"], agg["id"]),
        (agg["id"], end["id"]),
    ]
    return True


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--path", default="/arbitrate/by-ids")
    parser.add_argument("--body", default=DEFAULT_BODY)
    parser.add_argument("--name", default="TEST_HTTP_by_ids")
    parser.add_argument("--id", default=None)
    args = parser.parse_args(argv)

    resources, workflow = load_workflow(args.input)
    build_http_workflow(
        workflow,
        args.endpoint,
        args.path,
        args.body,
        args.name,
        args.id,
    )
    validate(workflow)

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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

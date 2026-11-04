# -*- coding: utf-8 -*-
"""Patch an exported AgentArts workflow JSONL for the arbitration engine.

What it does:
1. Replaces the broken Object memory variables `clause_a` / `clause_b`
   (whose schema was `{clause_a: string}` and therefore reached the code
   node as `{"clause_a": ""}`) with flat scalar variables.
2. Rewrites the code node inputs to reference those flat scalars.
3. Makes both SetVariable branches emit the engine's `reason` instead of
   a hard-coded string.
4. Optionally syncs the code node body with the current adapter file.

Usage:
    python scripts/patch_agentarts_workflow.py \
        --input D:/download/workflow_TEST_20261104235424.jsonl \
        --output D:/download/workflow_TEST_fixed_20261104.jsonl \
        --adapter arbiter/agentarts_adapter.py
"""

import argparse
import json
from pathlib import Path

FLAT_SCALARS = (
    ("has_conflict", "integer", "0 无冲突 / 1 有冲突", 1, True),
    ("a_level", "integer", "A 条款效力层级 1-6", 4, True),
    ("a_effective", "string", "A 生效日期 YYYY-MM-DD", "2008-12-01", True),
    ("a_scope", "string", "A 适用范围标签，逗号分隔；通用写 通用", "通用", False),
    ("b_level", "integer", "B 条款效力层级 1-6", 4, True),
    ("b_effective", "string", "B 生效日期 YYYY-MM-DD", "2018-06-01", True),
    ("b_scope", "string", "B 适用范围标签，逗号分隔；通用写 通用", "通用", False),
)


def memory_entry(name, type_name, description, default, required):
    return {
        "name": name,
        "type": type_name,
        "description": description,
        "required": required,
        "source": "pre_defined",
        "value": {"type": "generated", "hint": "", "default": default},
        "aging_level": "session",
        "storage_method": "assignment",
    }


def code_input(name, type_name, required):
    return {
        "name": name,
        "type": type_name,
        "description": "",
        "required": required,
        "source": "user",
        "reflection": False,
        "value": {
            "type": "ref",
            "content": {
                "ref_node_id": "node_start",
                "ref_var_name": "memory.%s" % name,
                "source": "pre_defined",
            },
            "hint": "",
        },
    }


def reason_ref():
    return {
        "type": "string",
        "value": {
            "type": "ref",
            "content": {
                "ref_node_id": None,  # filled by caller
                "ref_var_name": "reason",
                "source": "user",
            },
            "hint": "",
        },
    }


def patch_workflow(workflow, adapter_text=None):
    dsl = workflow["dsl"]

    # --- memory: drop broken objects, keep answer, upsert flat scalars ---
    names = {entry["name"] for entry in dsl["configs"]["memory"]}
    dsl["configs"]["memory"] = [
        entry
        for entry in dsl["configs"]["memory"]
        if entry["name"] not in ("clause_a", "clause_b")
    ]
    by_name = {entry["name"]: entry for entry in dsl["configs"]["memory"]}
    for name, type_name, description, default, required in FLAT_SCALARS:
        by_name[name] = memory_entry(name, type_name, description, default, required)
    order = ["answer"] + [row[0] for row in FLAT_SCALARS]
    dsl["configs"]["memory"] = [by_name[name] for name in order if name in by_name]

    # --- code node: flat inputs ---
    code_node = next(node for node in dsl["nodes"] if node["type"] == "Code")
    old_inputs = {item["name"]: item for item in code_node["inputs"]}
    inputs = []
    if "input" in old_inputs:
        inputs.append(old_inputs["input"])
    for name, type_name, _description, _default, required in FLAT_SCALARS:
        inputs.append(code_input(name, type_name, required))
    code_node["inputs"] = inputs
    if adapter_text is not None:
        code_node["configs"]["code"] = adapter_text

    # --- branch outputs: use engine reason, not hard-coded text ---
    for node in dsl["nodes"]:
        if node["type"] != "SetVariable":
            continue
        settings = node.get("configs", {}).get("settings", [])
        if settings:
            settings[0]["right"] = reason_ref()
            settings[0]["right"]["value"]["content"]["ref_node_id"] = code_node["id"]

    return workflow


def validate(workflow):
    dsl = workflow["dsl"]
    node_ids = {node["id"] for node in dsl["nodes"]}
    memory_names = {entry["name"] for entry in dsl["configs"]["memory"]}

    def walk(value):
        if isinstance(value, dict):
            if value.get("type") == "ref":
                content = value.get("content", {})
                node_id = content.get("ref_node_id")
                var_name = content.get("ref_var_name", "")
                if node_id not in (None, "node_start"):
                    assert node_id in node_ids, "dangling ref node: %r" % node_id
                if var_name.startswith("memory."):
                    name = var_name.split(".", 1)[1]
                    assert name in memory_names, "dangling memory ref: %r" % var_name
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(dsl)
    code_node = next(node for node in dsl["nodes"] if node["type"] == "Code")
    assert "clause_a" not in {item["name"] for item in code_node["inputs"]}
    assert "a_level" in {item["name"] for item in code_node["inputs"]}
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--adapter", default=None)
    args = parser.parse_args()

    source = Path(args.input)
    lines = [line for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    resources = [json.loads(line) for line in lines]
    workflow = next(item for item in resources if item.get("resource_type") == "workflow")

    adapter_text = None
    if args.adapter:
        adapter_text = Path(args.adapter).read_text(encoding="utf-8")

    patch_workflow(workflow, adapter_text)
    validate(workflow)

    output = Path(args.output)
    output.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in resources)
        + "\n",
        encoding="utf-8",
    )
    print("wrote %s" % output)
    print("memory:", [entry["name"] for entry in workflow["dsl"]["configs"]["memory"]])
    print("code inputs:", [item["name"] for item in next(n for n in workflow["dsl"]["nodes"] if n["type"] == "Code")["inputs"]])


if __name__ == "__main__":
    main()

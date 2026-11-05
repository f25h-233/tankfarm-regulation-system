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

DEFAULT_LLM_PROMPT = (
    Path(__file__).resolve().parents[1]
    / "integrations"
    / "agentarts"
    / "llm_conflict_prompt.txt"
)
CODE_OUTPUTS = (
    ("verdict", "integer", "规则引擎结论"),
    ("reason", "string", "判定依据"),
    ("rule_id", "string", "命中的规则 ID"),
    ("trace_json", "string", "规则求值链（JSON 字符串）"),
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


def code_output(name, type_name, description):
    return {
        "name": name,
        "type": type_name,
        "description": description,
        "required": True,
        "source": "user",
        "reflection": False,
        "value": {"default": "", "type": "generated", "hint": ""},
    }


def llm_input(node_id):
    return {
        "name": "input",
        "type": "string",
        "description": "LLM 冲突检测原始输出",
        "required": True,
        "source": "user",
        "reflection": False,
        "value": {
            "type": "ref",
            "content": {
                "ref_node_id": node_id,
                "ref_var_name": "raw_output",
                "source": "user",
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


def patch_workflow(workflow, adapter_text=None, llm_prompt=None, mode="test"):
    dsl = workflow["dsl"]

    # --- memory: drop broken objects, keep answer, upsert flat scalars ---
    skipped = ("has_conflict",) if mode == "llm" else ()
    dsl["configs"]["memory"] = [
        entry
        for entry in dsl["configs"]["memory"]
        if entry["name"] not in ("clause_a", "clause_b") + skipped
    ]
    by_name = {entry["name"]: entry for entry in dsl["configs"]["memory"]}
    for name, type_name, description, default, required in FLAT_SCALARS:
        if name in skipped:
            continue
        by_name[name] = memory_entry(name, type_name, description, default, required)
    order = ["answer"] + [row[0] for row in FLAT_SCALARS if row[0] not in skipped]
    dsl["configs"]["memory"] = [by_name[name] for name in order if name in by_name]

    # --- code node: inputs / outputs ---
    code_node = next(node for node in dsl["nodes"] if node["type"] == "Code")
    llm_node = next(node for node in dsl["nodes"] if node["type"] == "LLM")
    old_inputs = {item["name"]: item for item in code_node["inputs"]}
    inputs = []
    if mode == "llm":
        inputs.append(llm_input(llm_node["id"]))
    elif "input" in old_inputs:
        inputs.append(old_inputs["input"])
    for name, type_name, _description, _default, required in FLAT_SCALARS:
        if mode == "llm" and name == "has_conflict":
            continue
        inputs.append(code_input(name, type_name, required))
    code_node["inputs"] = inputs
    code_node["outputs"] = [code_output(*row) for row in CODE_OUTPUTS]
    if adapter_text is not None:
        code_node["configs"]["code"] = adapter_text

    # --- LLM: deterministic conflict detection prompt ---
    if llm_prompt is not None:
        llm_node["configs"]["system_prompt"] = llm_prompt
        llm_node["configs"]["temperature"] = 0
        llm_node["configs"]["enable_thinking"] = False

    # --- branch outputs: use engine reason, not hard-coded text ---
    for node in dsl["nodes"]:
        if node["type"] != "SetVariable":
            continue
        settings = node.get("configs", {}).get("settings", [])
        if settings:
            settings[0]["right"] = reason_ref()
            settings[0]["right"]["value"]["content"]["ref_node_id"] = code_node["id"]

    return workflow


def validate(workflow, mode="test"):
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
    assert [item["name"] for item in code_node["outputs"]] == [
        row[0] for row in CODE_OUTPUTS
    ]
    input_names = {item["name"] for item in code_node["inputs"]}
    input_ref = next(item for item in code_node["inputs"] if item["name"] == "input")
    if mode == "test":
        assert "has_conflict" in input_names
        assert input_ref["value"]["content"]["ref_node_id"] == "node_start"
    else:
        assert "has_conflict" not in input_names
        llm_node = next(node for node in dsl["nodes"] if node["type"] == "LLM")
        assert input_ref["value"]["content"]["ref_node_id"] == llm_node["id"]
        assert input_ref["value"]["content"]["ref_var_name"] == "raw_output"
        assert llm_node["configs"].get("system_prompt")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--adapter", default=None)
    parser.add_argument("--mode", choices=("test", "llm"), default="test")
    parser.add_argument("--llm-prompt", default=str(DEFAULT_LLM_PROMPT))
    args = parser.parse_args(argv)

    source = Path(args.input)
    lines = [line for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    resources = [json.loads(line) for line in lines]
    workflow = next(item for item in resources if item.get("resource_type") == "workflow")

    adapter_text = None
    if args.adapter:
        adapter_text = Path(args.adapter).read_text(encoding="utf-8")
    llm_prompt = Path(args.llm_prompt).read_text(encoding="utf-8")

    patch_workflow(workflow, adapter_text, llm_prompt, args.mode)
    validate(workflow, args.mode)

    output = Path(args.output)
    output.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in resources)
        + "\n",
        encoding="utf-8",
    )
    print("wrote %s" % output)
    print("mode:", args.mode)
    print("memory:", [entry["name"] for entry in workflow["dsl"]["configs"]["memory"]])
    print(
        "code inputs:",
        [item["name"] for item in next(n for n in workflow["dsl"]["nodes"] if n["type"] == "Code")["inputs"]],
    )
    print(
        "code outputs:",
        [item["name"] for item in next(n for n in workflow["dsl"]["nodes"] if n["type"] == "Code")["outputs"]],
    )


if __name__ == "__main__":
    main()

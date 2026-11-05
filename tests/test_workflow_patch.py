# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH_PATH = ROOT / "scripts" / "patch_agentarts_workflow.py"
TEST_WORKFLOW = ROOT / "integrations" / "agentarts" / "workflow_TEST_fixed_20261104.jsonl"
LLM_WORKFLOW = ROOT / "integrations" / "agentarts" / "workflow_E2E_llm_20261105.jsonl"


def _load_patch_module():
    spec = importlib.util.spec_from_file_location("patch_under_test", str(PATCH_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_workflow(path):
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    resources = [json.loads(line) for line in lines]
    workflow = next(item for item in resources if item.get("resource_type") == "workflow")
    return resources, workflow


def _code_node(workflow):
    return next(node for node in workflow["dsl"]["nodes"] if node["type"] == "Code")


def test_test_mode_declares_four_outputs_and_keeps_memory_flag():
    patcher = _load_patch_module()
    _resources, workflow = _load_workflow(TEST_WORKFLOW)
    patcher.patch_workflow(workflow, adapter_text="# code", llm_prompt="PROMPT", mode="test")
    code = _code_node(workflow)
    assert [item["name"] for item in code["outputs"]] == ["verdict", "reason", "rule_id", "trace_json"]
    inputs = {item["name"]: item for item in code["inputs"]}
    assert "has_conflict" in inputs
    assert inputs["input"]["value"]["content"]["ref_node_id"] == "node_start"
    llm = next(node for node in workflow["dsl"]["nodes"] if node["type"] == "LLM")
    assert llm["configs"]["system_prompt"] == "PROMPT"
    assert llm["configs"]["temperature"] == 0


def test_llm_mode_wires_llm_output_and_drops_manual_flag():
    patcher = _load_patch_module()
    _resources, workflow = _load_workflow(TEST_WORKFLOW)
    patcher.patch_workflow(workflow, adapter_text="# code", llm_prompt="PROMPT", mode="llm")
    code = _code_node(workflow)
    inputs = {item["name"]: item for item in code["inputs"]}
    memory_names = {entry["name"] for entry in workflow["dsl"]["configs"]["memory"]}
    assert "has_conflict" not in inputs
    assert "has_conflict" not in memory_names
    assert inputs["input"]["value"]["content"]["ref_node_id"] == "node_llm"
    assert inputs["input"]["value"]["content"]["ref_var_name"] == "raw_output"
    assert patcher.validate(workflow, "llm") is True


def test_committed_workflows_are_patched():
    patcher = _load_patch_module()
    for path, mode in ((TEST_WORKFLOW, "test"), (LLM_WORKFLOW, "llm")):
        _resources, workflow = _load_workflow(path)
        code = _code_node(workflow)
        assert [item["name"] for item in code["outputs"]] == ["verdict", "reason", "rule_id", "trace_json"]
        inputs = {item["name"] for item in code["inputs"]}
        memory_names = {entry["name"] for entry in workflow["dsl"]["configs"]["memory"]}
        if mode == "llm":
            assert "has_conflict" not in inputs
            assert "has_conflict" not in memory_names
        else:
            assert "has_conflict" in inputs
            assert "has_conflict" in memory_names
        patcher.validate(workflow, mode)

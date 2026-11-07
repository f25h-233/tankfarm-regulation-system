# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

import pytest

from arbiter.rules import arbitrate

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "build_mg1_workflows.py"
BASE_PATH = ROOT / "integrations" / "agentarts" / "workflow_TEST_fixed_20261104.jsonl"


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "build_mg1_under_test", str(SCRIPT_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build(case_name):
    script = _load_script()
    base_resources, _base = script.load_workflow(BASE_PATH)
    case = next(item for item in script.MG1_CASES if item["name"] == case_name)
    resources = script.deep_copy(base_resources)
    workflow = next(
        item for item in resources if item.get("resource_type") == "workflow"
    )
    script.build_variant(workflow, case)
    script.validate(workflow, case)
    return script, case, workflow


def test_cases_cover_six_expected_rules():
    script = _load_script()
    assert [(case["slug"], case["verdict"], case["rule_id"]) for case in script.MG1_CASES] == [
        ("R2", 2, "R2"),
        ("R4", 1, "R4"),
        ("R2R4", 0, "R2/R4"),
        ("R0", 3, "R0"),
        ("R0b", 0, "R0b"),
        ("R3", 0, "R3"),
    ]


def test_variant_prefills_memory_and_adds_formatter():
    _script, case, workflow = _build("TEST_MG1_R4")
    dsl = workflow["dsl"]
    by_name = {entry["name"]: entry for entry in dsl["configs"]["memory"]}
    assert by_name["a_scope"]["value"]["default"] == "石油化工,动火作业"
    assert by_name["a_effective"]["value"]["default"] == "2018-01-01"
    assert [node["type"] for node in dsl["nodes"]] == [
        "Start",
        "Code",
        "Code",
        "Branch",
        "SetVariable",
        "SetVariable",
        "Aggregation",
        "End",
    ]
    formatter = dsl["nodes"][2]
    assert formatter["id"] == "node_mg1_format"
    code = dsl["nodes"][1]
    for item in formatter["inputs"]:
        content = item["value"]["content"]
        assert content["ref_node_id"] == code["id"]
        assert content["ref_var_name"] == item["name"]
        assert content["source"] == "user"


def test_variant_has_no_llm_and_branch_still_uses_code_verdict():
    _script, _case, workflow = _build("TEST_MG1_R0b")
    dsl = workflow["dsl"]
    assert all(node["type"] != "LLM" for node in dsl["nodes"])
    branch = next(node for node in dsl["nodes"] if node["type"] == "Branch")
    code = next(node for node in dsl["nodes"] if node["type"] == "Code")
    for branch_def in branch["branches"]:
        if branch_def["id"] == "default":
            continue
        condition = branch_def["configs"]["conditions"][0]
        assert condition["left"]["value"]["content"]["ref_node_id"] == code["id"]
        assert condition["left"]["value"]["content"]["ref_var_name"] == "verdict"


def test_formatter_code_includes_all_debug_fields():
    script = _load_script()
    namespace = {}
    exec(script.FORMATTER_CODE, namespace)
    result = namespace["main"](
        {
            "verdict": 2,
            "reason": "同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）",
            "rule_id": "R2",
            "trace_json": '[{"rule":"R0","hit":false,"detail":"has_conflict=1"}]',
        }
    )
    answer = result["answer"]
    assert "verdict=2" in answer
    assert "rule_id=R2" in answer
    assert "同层级，新法优于旧法" in answer
    assert '"rule":"R0"' in answer


def test_cli_writes_six_files(tmp_path):
    script = _load_script()
    code = script.main(
        [
            "--input",
            str(BASE_PATH),
            "--out-dir",
            str(tmp_path),
            "--date",
            "20261107",
        ]
    )
    assert code == 0
    files = sorted(tmp_path.glob("workflow_MG1_*_20261107.jsonl"))
    assert len(files) == 6
    ids = set()
    names = set()
    for path in files:
        resources, workflow = script.load_workflow(path)
        assert len(resources) == 3
        ids.add(workflow["resource_id"])
        names.add(workflow["metadata"]["name"])
    assert len(ids) == 6
    assert len(names) == 6


def test_all_cases_match_engine_and_debug_answer():
    script = _load_script()
    namespace = {}
    exec(script.FORMATTER_CODE, namespace)
    for case in script.MG1_CASES:
        memory = case["memory"]
        payload = {
            "has_conflict": memory["has_conflict"],
            "clause_a": {
                "level": memory["a_level"],
                "effective_date": memory["a_effective"],
                "scope": memory["a_scope"],
            },
            "clause_b": {
                "level": memory["b_level"],
                "effective_date": memory["b_effective"],
                "scope": memory["b_scope"],
            },
        }
        result = arbitrate(payload)
        assert result["verdict"] == case["verdict"], case["name"]
        assert result["rule_id"] == case["rule_id"], case["name"]
        answer = namespace["main"](
            {
                "verdict": result["verdict"],
                "reason": result["reason"],
                "rule_id": result["rule_id"],
                "trace_json": json.dumps(result["trace"], ensure_ascii=False),
            }
        )["answer"]
        assert "verdict=%s" % result["verdict"] in answer
        assert "rule_id=%s" % result["rule_id"] in answer
        assert result["reason"] in answer


def test_validation_rejects_wrong_memory_default():
    script, case, workflow = _build("TEST_MG1_R2")
    workflow["dsl"]["configs"]["memory"][1]["value"]["default"] = 99
    with pytest.raises(AssertionError):
        script.validate(workflow, case)

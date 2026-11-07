# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "build_http_workflow.py"
RAW_PATH = ROOT / "integrations" / "agentarts" / "workflow_TEST_20261107154823.jsonl"


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "build_http_workflow_under_test", str(SCRIPT_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_raw():
    script = _load_script()
    return script, script.load_workflow(RAW_PATH)


def test_raw_export_contains_http_node():
    _script, (_resources, workflow) = _load_raw()
    http = next(node for node in workflow["dsl"]["nodes"] if node["type"] == "Http")
    assert http["outputs"][0]["name"] == "body"
    assert http["configs"]["request_type"] == "JSON"


def test_builds_http_answer_chain():
    script, (_resources, workflow) = _load_raw()
    body = '{"has_conflict":1,"clause_a_id":"demo-c1","clause_b_id":"demo-c2"}'
    script.build_http_workflow(
        workflow,
        "https://example.test",
        body=body,
        new_id="00000000-0000-0000-0000-000000000001",
    )
    assert script.validate(workflow) is True
    dsl = workflow["dsl"]
    assert [node["type"] for node in dsl["nodes"]] == [
        "Start",
        "Http",
        "SetVariable",
        "Aggregation",
        "End",
    ]
    http = dsl["nodes"][1]
    set_var = dsl["nodes"][2]
    agg = dsl["nodes"][3]
    end = dsl["nodes"][4]
    assert http["configs"]["endpoint"] == "https://example.test"
    assert http["configs"]["path"] == "/arbitrate/by-ids"
    assert http["configs"]["request_body"] == body
    assert [item["name"] for item in http["inputs"]] == ["query", "headers"]
    right = set_var["configs"]["settings"][0]["right"]["value"]["content"]
    assert right == {
        "ref_node_id": http["id"],
        "ref_var_name": "body",
        "source": "system",
    }
    answer = next(item for item in end["inputs"] if item["name"] == "answer")
    assert answer["value"]["content"] == {
        "ref_node_id": agg["id"],
        "ref_var_name": "group1",
        "source": "user",
    }
    assert [entry["name"] for entry in dsl["configs"]["memory"]] == ["answer"]
    assert [(edge["source"], edge["target"]) for edge in dsl["edges"]] == [
        (dsl["nodes"][0]["id"], http["id"]),
        (http["id"], set_var["id"]),
        (set_var["id"], agg["id"]),
        (agg["id"], end["id"]),
    ]


def test_assigns_new_workflow_id_and_name():
    script, (_resources, workflow) = _load_raw()
    old_id = workflow["resource_id"]
    script.build_http_workflow(
        workflow,
        "https://example.test",
        name="TEST_HTTP_by_ids",
        new_id="00000000-0000-0000-0000-000000000002",
    )
    assert workflow["resource_id"] == "00000000-0000-0000-0000-000000000002"
    assert workflow["dsl"]["id"] == "00000000-0000-0000-0000-000000000002"
    assert workflow["metadata"]["id"] == "00000000-0000-0000-0000-000000000002"
    assert workflow["metadata"]["name"] == "TEST_HTTP_by_ids"
    assert old_id not in workflow["metadata"]["dsl_path"]
    assert "00000000-0000-0000-0000-000000000002" in workflow["metadata"]["dsl_path"]


def test_validate_rejects_bad_request_body():
    script, (_resources, workflow) = _load_raw()
    script.build_http_workflow(
        workflow,
        "https://example.test",
        body="{not json",
        new_id="00000000-0000-0000-0000-000000000003",
    )
    with pytest.raises(Exception):
        script.validate(workflow)


def test_validate_rejects_missing_endpoint():
    script, (_resources, workflow) = _load_raw()
    script.build_http_workflow(
        workflow,
        "",
        new_id="00000000-0000-0000-0000-000000000004",
    )
    with pytest.raises(AssertionError):
        script.validate(workflow)


def test_formatted_mode_adds_code_node_and_readable_answer():
    script, (_resources, workflow) = _load_raw()
    script.build_http_workflow(
        workflow,
        "https://example.test",
        format_output=True,
        new_id="00000000-0000-0000-0000-000000000006",
    )
    assert script.validate(workflow, format_output=True) is True
    dsl = workflow["dsl"]
    assert [node["type"] for node in dsl["nodes"]] == [
        "Start",
        "Http",
        "Code",
        "SetVariable",
        "Aggregation",
        "End",
    ]
    http = dsl["nodes"][1]
    code = dsl["nodes"][2]
    set_var = dsl["nodes"][3]
    assert code["inputs"][0]["value"]["content"] == {
        "ref_node_id": http["id"],
        "ref_var_name": "body",
        "source": "system",
    }
    right = set_var["configs"]["settings"][0]["right"]["value"]["content"]
    assert right == {
        "ref_node_id": code["id"],
        "ref_var_name": "answer",
        "source": "user",
    }


def test_formatter_code_turns_json_into_readable_answer():
    script, _loaded = _load_raw()
    namespace = {}
    exec(script.FORMATTER_CODE, namespace)
    body = json.dumps(
        {
            "verdict": 2,
            "winner": "b",
            "rule_id": "R2",
            "reason": "同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）",
            "trace": [],
        },
        ensure_ascii=False,
    )
    result = namespace["main"]({"input": body})
    assert result["answer"] == (
        "B 优先（规则 R2）：同层级，新法优于旧法："
        "B 生效更晚（2018-06-01 > 2008-12-01）"
    )
    assert result["verdict"] == 2
    assert result["rule_id"] == "R2"


def test_formatter_prefixes_abstention():
    script, _loaded = _load_raw()
    namespace = {}
    exec(script.FORMATTER_CODE, namespace)
    body = json.dumps(
        {
            "verdict": 0,
            "winner": None,
            "rule_id": "R2/R4",
            "reason": "规则冲突：特别法指向 A，新法指向 B，现行法未规定二者优先顺序，转人工",
            "trace": [],
        },
        ensure_ascii=False,
    )
    result = namespace["main"]({"input": body})
    assert result["answer"].startswith("弃权，转人工（规则 R2/R4）：")
    assert result["verdict"] == 0


def test_cli_writes_a_valid_workflow(tmp_path):
    script, _loaded = _load_raw()
    output = tmp_path / "workflow_http.jsonl"
    code = script.main(
        [
            "--input",
            str(RAW_PATH),
            "--output",
            str(output),
            "--endpoint",
            "https://example.test",
            "--name",
            "TEST_HTTP_cli",
            "--id",
            "00000000-0000-0000-0000-000000000005",
        ]
    )
    assert code == 0
    resources, workflow = script.load_workflow(output)
    assert len(resources) == 3
    assert workflow["metadata"]["name"] == "TEST_HTTP_cli"
    assert script.validate(workflow) is True

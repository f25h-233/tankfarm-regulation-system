# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "build_http_workflow.py"
CASES = [
    (
        ROOT / "integrations" / "agentarts" / "workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl",
        "c_syt6444_5_6_1",
        "c_sy6303_6_1",
    ),
    (
        ROOT / "integrations" / "agentarts" / "workflow_HTTP_by_ids_m3_r1_20261116.jsonl",
        "c_gb_5_2_7",
        "c_syt6444_5_6_4_b",
    ),
]


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "build_http_workflow_m3_under_test", str(SCRIPT_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_m3_workflows_use_real_clause_ids_and_ecs_endpoint():
    script = _load_script()
    for path, clause_a, clause_b in CASES:
        _resources, workflow = script.load_workflow(path)
        http = next(node for node in workflow["dsl"]["nodes"] if node["type"] == "Http")
        assert http["configs"]["endpoint"] == "http://1.95.183.6:8000"
        assert json.loads(http["configs"]["request_body"]) == {
            "has_conflict": 1,
            "clause_a_id": clause_a,
            "clause_b_id": clause_b,
        }
        assert script.validate(workflow, format_output=True) is True


def test_m3_workflow_ids_exist_in_conflicts_csv():
    import csv

    with (ROOT / "docs" / "m3-conflicts.csv").open(
        "r", encoding="utf-8-sig", newline=""
    ) as handle:
        pairs = {
            (row["clause_a_id"], row["clause_b_id"])
            for row in csv.DictReader(handle)
        }
    for _path, clause_a, clause_b in CASES:
        assert (clause_a, clause_b) in pairs

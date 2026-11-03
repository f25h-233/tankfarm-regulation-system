import copy

import pytest

from arbiter.rules import RULE_IDS, arbitrate
from tests.cases import CASES


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_verdict_rule_and_trace(case):
    result = arbitrate(copy.deepcopy(case["payload"]))
    assert result["verdict"] == case["verdict"]
    assert result["rule_id"] == case["rule_id"]
    assert [entry["rule"] for entry in result["trace"]] == case["trace_rules"]


def test_rule_ids_are_the_documented_sequence():
    assert RULE_IDS == ("R0", "R0b", "R1", "R2", "R4", "R3")


def test_winner_contract():
    for case in CASES:
        result = arbitrate(copy.deepcopy(case["payload"]))
        if result["verdict"] == 1:
            assert result["winner"] == "a"
        elif result["verdict"] == 2:
            assert result["winner"] == "b"
        else:
            assert result["winner"] is None


def test_trace_shape():
    for case in CASES:
        result = arbitrate(copy.deepcopy(case["payload"]))
        assert result["trace"]
        for entry in result["trace"]:
            assert set(entry) == {"rule", "hit", "detail"}
            assert isinstance(entry["hit"], bool)
            assert isinstance(entry["detail"], str) and entry["detail"]
            assert entry["rule"] in RULE_IDS


def test_reason_messages():
    by_name = {case["name"]: case for case in CASES}
    assert arbitrate(by_name["01_same_level_b_newer"]["payload"])["reason"] == (
        "同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）"
    )
    assert arbitrate(by_name["02_same_level_a_newer"]["payload"])["reason"] == (
        "同层级，新法优于旧法：A 生效更晚（2020-01-01 > 2010-01-01）"
    )
    assert arbitrate(by_name["03_a_higher_authority"]["payload"])["reason"] == (
        "上位法优先：A 效力层级（3）高于 B（4）"
    )
    assert arbitrate(by_name["04_b_higher_authority_and_older"]["payload"])["reason"] == (
        "上位法优先：B 效力层级（2）高于 A（5）"
    )
    assert arbitrate(by_name["05_complete_tie"]["payload"])["reason"] == (
        "规则用尽：层级相同且生效日期相同，无法判定，转人工"
    )
    assert arbitrate(by_name["06_no_conflict"]["payload"])["reason"] == (
        "无冲突，不触发仲裁（has_conflict=0）"
    )
    assert "clause_a.level 不可用" in arbitrate(by_name["07_a_level_missing"]["payload"])["reason"]
    assert "clause_b.effective_date 不可解析" not in arbitrate(
        by_name["08_date_unparseable"]["payload"]
    )["reason"]
    assert "clause_a.effective_date 不可解析" in arbitrate(
        by_name["08_date_unparseable"]["payload"]
    )["reason"]
    assert "level 不可用（99）" in arbitrate(by_name["09_level_out_of_range"]["payload"])["reason"]
    assert "clause_a 缺失或不是对象" in arbitrate(
        by_name["10_a_missing_entirely"]["payload"]
    )["reason"]


def test_level_precedes_date():
    payload = {
        "has_conflict": 1,
        "clause_a": {"id": "a", "level": 5, "effective_date": "2020-01-01"},
        "clause_b": {"id": "b", "level": 2, "effective_date": "2010-01-01"},
    }
    result = arbitrate(payload)
    assert result["verdict"] == 2
    assert result["rule_id"] == "R1"
    assert [entry["rule"] for entry in result["trace"]] == ["R0", "R0b", "R1"]


def test_r4_reason_messages():
    by_name = {case["name"]: case for case in CASES}
    assert arbitrate(by_name["28_r4_special_wins_same_date"]["payload"])["reason"] == (
        "特别法优于一般法：A 的适用范围（石油化工,动火作业）包含 B（通用）"
    )
    assert arbitrate(by_name["29_r4_special_b_wins_same_date"]["payload"])["reason"] == (
        "特别法优于一般法：B 的适用范围（石油化工,动火作业）包含 A（通用）"
    )
    assert arbitrate(by_name["30_r4_overrides_r2_conflict"]["payload"])["reason"] == (
        "规则冲突：特别法指向 A，新法指向 B，现行法未规定二者优先顺序，转人工"
    )
    assert arbitrate(by_name["31_r2_and_r4_agree"]["payload"])["reason"] == (
        "新法与特别法一致：A 同时满足生效更晚且范围更具体"
    )


def test_r4_conflict_trace_contains_both_hits():
    payload = {
        "has_conflict": 1,
        "clause_a": {
            "id": "a",
            "level": 4,
            "effective_date": "2015-01-01",
            "scope": "石油化工,动火作业",
        },
        "clause_b": {
            "id": "b",
            "level": 4,
            "effective_date": "2018-01-01",
            "scope": "通用",
        },
    }
    result = arbitrate(payload)
    assert result["verdict"] == 0
    assert result["rule_id"] == "R2/R4"
    assert result["winner"] is None
    hits = {entry["rule"] for entry in result["trace"] if entry["hit"]}
    assert hits == {"R2", "R4"}


def test_input_is_not_mutated():
    for case in CASES:
        payload = copy.deepcopy(case["payload"])
        snapshot = copy.deepcopy(payload)
        arbitrate(payload)
        assert payload == snapshot


@pytest.mark.parametrize("garbage", [None, 0, 1, "1", [], {}, object(), 3.14])
def test_never_raises_on_garbage(garbage):
    result = arbitrate(garbage)
    assert result["verdict"] == 0
    assert result["winner"] is None
    assert result["trace"]

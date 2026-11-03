"""Spec §9 的十个用例，外加 M1 边界输入。engine / API / adapter 三处复用。"""


def _clause(level, effective_date, clause_id):
    return {"id": clause_id, "level": level, "effective_date": effective_date}


def _payload(level_a, date_a, level_b, date_b, has_conflict=1,
             include_a=True, include_b=True,
             clause_a=None, clause_b=None):
    payload = {"has_conflict": has_conflict}
    if include_a:
        payload["clause_a"] = clause_a if clause_a is not None else _clause(level_a, date_a, "a")
    if include_b:
        payload["clause_b"] = clause_b if clause_b is not None else _clause(level_b, date_b, "b")
    return payload


SPEC_CASES = [
    {
        "name": "01_same_level_b_newer",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01"),
        "verdict": 2,
        "rule_id": "R2",
        "trace_rules": ["R0", "R0b", "R1", "R2"],
    },
    {
        "name": "02_same_level_a_newer",
        "payload": _payload(4, "2020-01-01", 4, "2010-01-01"),
        "verdict": 1,
        "rule_id": "R2",
        "trace_rules": ["R0", "R0b", "R1", "R2"],
    },
    {
        "name": "03_a_higher_authority",
        "payload": _payload(3, "2020-01-01", 4, "2020-01-01"),
        "verdict": 1,
        "rule_id": "R1",
        "trace_rules": ["R0", "R0b", "R1"],
    },
    {
        "name": "04_b_higher_authority_and_older",
        "payload": _payload(5, "2020-01-01", 2, "2010-01-01"),
        "verdict": 2,
        "rule_id": "R1",
        "trace_rules": ["R0", "R0b", "R1"],
    },
    {
        "name": "05_complete_tie",
        "payload": _payload(4, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R3"],
    },
    {
        "name": "06_no_conflict",
        "payload": _payload(4, "2018-01-01", 4, "2008-01-01", has_conflict=0),
        "verdict": 3,
        "rule_id": "R0",
        "trace_rules": ["R0"],
    },
    {
        "name": "07_a_level_missing",
        "payload": _payload(None, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "08_date_unparseable",
        "payload": _payload(4, "不是日期", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "09_level_out_of_range",
        "payload": _payload(99, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "10_a_missing_entirely",
        "payload": _payload(4, "2018-01-01", 4, "2018-01-01", include_a=False),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
]

EXTRA_CASES = [
    {
        "name": "11_has_conflict_false",
        "payload": _payload(4, "2018-01-01", 4, "2008-01-01", has_conflict=False),
        "verdict": 3,
        "rule_id": "R0",
        "trace_rules": ["R0"],
    },
    {
        "name": "12_has_conflict_float_one",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01", has_conflict=1.0),
        "verdict": 2,
        "rule_id": "R2",
        "trace_rules": ["R0", "R0b", "R1", "R2"],
    },
    {
        "name": "13_has_conflict_string",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01", has_conflict="1"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "14_has_conflict_missing",
        "payload": {"clause_a": _clause(4, "2008-12-01", "a"),
                    "clause_b": _clause(4, "2018-06-01", "b")},
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "15_has_conflict_two",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01", has_conflict=2),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "16_payload_not_object",
        "payload": [1, 2, 3],
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "17_clause_a_not_object",
        "payload": {"has_conflict": 1, "clause_a": "oops",
                    "clause_b": _clause(4, "2018-01-01", "b")},
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "18_level_zero",
        "payload": _payload(0, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "19_level_seven",
        "payload": _payload(7, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "20_level_bool",
        "payload": _payload(True, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "21_date_empty",
        "payload": _payload(4, "", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "22_date_null",
        "payload": _payload(4, None, 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "23_date_month_13",
        "payload": _payload(4, "2018-13-45", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "24_date_non_padded",
        "payload": _payload(4, "2018-1-1", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "25_date_compact",
        "payload": _payload(4, "20180101", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "26_date_feb_30",
        "payload": _payload(4, "2018-02-30", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "27_date_integer",
        "payload": _payload(4, 20180101, 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "28_r4_special_wins_same_date",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工,动火作业"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        ),
        "verdict": 1,
        "rule_id": "R4",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4"],
    },
    {
        "name": "29_r4_special_b_wins_same_date",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工,动火作业"},
        ),
        "verdict": 2,
        "rule_id": "R4",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4"],
    },
    {
        "name": "30_r4_overrides_r2_conflict",
        "payload": _payload(
            4, "2015-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2015-01-01", "scope": "石油化工,动火作业"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        ),
        "verdict": 0,
        "rule_id": "R2/R4",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4"],
    },
    {
        "name": "31_r2_and_r4_agree",
        "payload": _payload(
            4, "2018-01-01", 4, "2015-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工,动火作业"},
            clause_b={"id": "b", "level": 4, "effective_date": "2015-01-01", "scope": "通用"},
        ),
        "verdict": 1,
        "rule_id": "R2+R4",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4"],
    },
    {
        "name": "32_r4_disjoint_falls_to_r3",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "炼油"},
        ),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4", "R3"],
    },
    {
        "name": "33_r4_scope_missing_skips",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        ),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R3"],
    },
    {
        "name": "34_r4_proper_superset",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工,动火作业"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工"},
        ),
        "verdict": 1,
        "rule_id": "R4",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4"],
    },
    {
        "name": "35_r4_chinese_comma",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工，动火作业"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工"},
        ),
        "verdict": 1,
        "rule_id": "R4",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4"],
    },
    {
        "name": "36_r1_precedes_r4",
        "payload": _payload(
            3, "2010-01-01", 4, "2020-01-01",
            clause_a={"id": "a", "level": 3, "effective_date": "2010-01-01", "scope": "通用"},
            clause_b={"id": "b", "level": 4, "effective_date": "2020-01-01", "scope": "石油化工,动火作业"},
        ),
        "verdict": 1,
        "rule_id": "R1",
        "trace_rules": ["R0", "R0b", "R1"],
    },
    {
        "name": "37_r4_invalid_scope_type_skips",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": ["石油化工"]},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        ),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R3"],
    },
    {
        "name": "38_r4_both_general",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "*"},
        ),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R4", "R3"],
    },
    {
        "name": "39_r4_empty_scope_skips",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": ""},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        ),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R3"],
    },
    {
        "name": "40_r4_blank_scope_skips",
        "payload": _payload(
            4, "2018-01-01", 4, "2018-01-01",
            clause_a={"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": " , "},
            clause_b={"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        ),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R3"],
    },
]

CASES = SPEC_CASES + EXTRA_CASES

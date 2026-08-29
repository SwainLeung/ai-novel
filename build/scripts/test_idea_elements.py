#!/usr/bin/env python3
"""Regression tests for import clues and composable idea candidates."""

from idea_elements import build_clue, build_idea_element, compose_idea_elements, normalize_import_bundle, validate_import_bundle


def test_import_bundle_preserves_source_and_separates_abstraction() -> None:
    clue = build_clue("source-a", "outline", "p3", "角色在错误时间收到正确消息", normalized_claim="信息时机造成选择压力", confidence=0.8)
    element = build_idea_element("information_gap", "让正确消息在错误时机抵达，迫使角色暴露优先级", [clue["clue_id"]], confidence=0.7)
    bundle = normalize_import_bundle({"source": {"source_id": "source-a"}, "clues": [clue], "elements": [element]}, source_id="source-a")
    assert validate_import_bundle(bundle)["status"] == "pass"
    assert bundle["clues"][0]["raw_text"]
    assert bundle["idea_elements"][0]["canon_status"] == "not_canon"
    assert bundle["review_required"] is True


def test_composition_is_reversible_and_not_canon() -> None:
    first = build_idea_element("hook_shape", "从物证异常切入", ["clue-a"], confidence=0.5)
    second = build_idea_element("turn_method", "把局部胜利变成新的资源代价", ["clue-b"], confidence=0.6)
    result = compose_idea_elements([first, second], seed=11)
    assert result["status"] == "candidate"
    assert result["canon_status"] == "not_canon"
    assert result["reversible"] is True


if __name__ == "__main__":
    test_import_bundle_preserves_source_and_separates_abstraction()
    test_composition_is_reversible_and_not_canon()
    print("idea_elements=PASS")


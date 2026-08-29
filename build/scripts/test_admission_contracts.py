#!/usr/bin/env python3
"""Small regression tests for the pre-generation admission contract."""

from chapter_quality_guard import (
    build_admission_contract,
    build_persona_review,
    build_remediation_plan,
    format_admission_contract,
)
from story_variation_engine import build_variation_contract, format_variation_contract
from workflow_pipeline import preflight_allows_finalize


def test_contract_is_prompt_ready() -> None:
    contract = build_admission_contract({"title": "test", "core": "evidence", "hook": "pursuit"})
    text = format_admission_contract(contract)
    assert contract["version"] == "admission-v1"
    assert len(contract["dimensions"]) >= 5
    assert "500" in text
    assert "evidence" in text


def test_unresolved_report_has_ai_route_and_human_choices() -> None:
    opening = "".join(chr(code) for code in (0x95e8, 0x5916, 0x7684, 0x4fe1, 0x53f7, 0x7a81, 0x7136, 0x65ad, 0x4e86, 0x3002))
    beat = "".join(chr(code) for code in (0x5b63, 0x723d, 0x6ca1, 0x6709, 0x56de, 0x5934, 0x3002))
    body = opening + (beat * 500)
    gate = {
        "gate": "GENERAL_REVIEW",
        "risk_score": 55,
        "naturalness_score": 52,
        "structure": {"duplicate_sentence_ratio": 0.24, "bigram_diversity": 0.48, "structure_score": 58},
    }
    issues = [{"level": "WARNING", "category": "style_style_expression", "message": "template"}]
    persona = build_persona_review(body, gate, issues)
    plan = build_remediation_plan(body, gate, issues, persona, ai_attempts_completed=2)
    assert plan["status"] == "HUMAN_REQUIRED"
    assert plan["ai_actions"]
    assert plan["human_escalation_reasons"]
    assert len(plan["human_options"]) == 3
    assert len(plan["execution_route"]) == 5


def test_approved_report_does_not_escalate() -> None:
    opening = "".join(chr(code) for code in (0x95e8, 0x5916, 0x4f20, 0x6765, 0x4e09, 0x58f0, 0x6572, 0x51fb, 0x3002))
    beat = "".join(chr(code) for code in (0x5b63, 0x723d, 0x628a, 0x624b, 0x6309, 0x5728, 0x5200, 0x67c4, 0x4e0a, 0x3002))
    body = opening + (beat * 230)
    gate = {
        "gate": "HUMAN_REVIEW",
        "risk_score": 10,
        "naturalness_score": 82,
        "structure": {"duplicate_sentence_ratio": 0.03, "bigram_diversity": 0.72, "structure_score": 80},
    }
    persona = build_persona_review(body, gate, [])
    plan = build_remediation_plan(body, gate, [], persona)
    assert persona["approved"] is True
    assert plan["status"] == "AI_APPROVED"
    assert plan["human_required"] is False


def test_variation_contract_preserves_canon_and_changes_route() -> None:
    first = build_variation_contract(7, {"core": "evidence", "character_choice": "choice"}, seed=17)
    second = build_variation_contract(7, {"core": "evidence", "character_choice": "choice"}, seed=19)
    assert first["version"] == "variation-v1"
    assert first["canon_lock"]
    assert first["selected"]
    assert "anti_flatness" in format_variation_contract(first)
    assert first["seed"] != second["seed"]


def test_failed_quality_process_cannot_finalize() -> None:
    allowed, reason = preflight_allows_finalize({"preflight_process_returncode": 1})
    assert allowed is False
    assert "质量门禁进程失败" in reason



if __name__ == "__main__":
    test_contract_is_prompt_ready()
    test_unresolved_report_has_ai_route_and_human_choices()
    test_approved_report_does_not_escalate()
    test_variation_contract_preserves_canon_and_changes_route()
    test_failed_quality_process_cannot_finalize()
    print("admission_contracts=PASS")

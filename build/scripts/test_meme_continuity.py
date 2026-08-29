#!/usr/bin/env python3
"""Regression tests for character-level meme continuity and implicit labels."""

import json
from pathlib import Path

from meme_continuity import (
    build_character_meme_continuity,
    build_meme_continuity_context,
    suggest_meme_usage_candidates,
    validate_meme_continuity,
)
from entity_outline_contract import build_plan_context
from story_variation_engine import build_variation_contract


ROOT = Path(__file__).resolve().parents[2]
BANK = json.loads((ROOT / "build" / "dict" / "meme_bank.json").read_text(encoding="utf-8"))["entries"]


def test_repeated_translated_consumption_forms_provisional_label() -> None:
    first, second, third = BANK[5], BANK[6], BANK[7]
    rows = [
        {"chapter": 10, "meme_usage": [{"character_id": "char_a", "meme_id": first["id"], "surface_mode": "dialogue", "transform_mode": "world_slang", "evidence": "冷声说出一句本地黑话"}]},
        {"chapter": 11, "meme_usage": [{"character_id": "char_a", "meme_id": second["id"], "surface_mode": "action", "transform_mode": "object_metaphor", "observed_by": ["char_b"], "evidence": "把代价折成一枚缺口筹码"}]},
        {"chapter": 12, "meme_usage": [{"character_id": "char_a", "meme_id": third["id"], "surface_mode": "relationship", "transform_mode": "world_slang", "observed_by": ["char_b"], "evidence": "用同一套冷话回应试探"}]},
    ]
    result = build_character_meme_continuity(rows, entries=BANK)
    profile = result["characters"]["char_a"]
    assert result["errors"] == []
    assert profile["usage_count"] == 3
    assert profile["implicit_labels"][0]["maturity"] == "established"
    assert profile["implicit_labels"][0]["canon_status"] == "review_required"
    assert profile["continuity_signals"]
    context = build_meme_continuity_context(["char_a"], result)
    assert context["characters"][0]["implicit_labels"]


def test_continuity_audit_warns_on_mechanical_repetition() -> None:
    meme_id = BANK[5]["id"]
    rows = [
        {"chapter": chapter, "meme_usage": [{"character_id": "char_a", "meme_id": meme_id, "surface_mode": "dialogue", "transform_mode": "world_slang", "evidence": "重复的世界内表达"}]}
        for chapter in (20, 21, 22, 23)
    ]
    report = validate_meme_continuity(rows, entries=BANK)
    assert report["status"] == "warning"
    assert any("adjacent chapters" in warning for warning in report["warnings"])
    assert any("window" in warning for warning in report["warnings"])


def test_selected_candidate_is_not_counted_without_explicit_usage_event() -> None:
    contract = build_variation_contract(
        30,
        {"meme_context": {"character_ids": ["char_a"]}},
        seed=3,
    )
    result = build_character_meme_continuity([{"chapter": 30, "variation_contract": contract}], entries=BANK)
    assert result["event_count"] == 0
    assert result["characters"] == {}
    assert contract["meme_usage_contract"]["do_not_promote_to_canon_automatically"] is True


def test_text_extractor_stays_review_only() -> None:
    meme = BANK[0]
    result = suggest_meme_usage_candidates(12, f"现场有人说：{meme['label']}。", entries=BANK[:3])
    assert result["candidate_count"] >= 1
    candidate = result["candidates"][0]
    assert candidate["status"] == "candidate"
    assert candidate["character_id"] is None
    assert candidate["requires_ai_confirmation"] is True
    assert candidate["do_not_promote_automatically"] is True
    assert result["auto_promote_to_canon"] is False


def test_entity_plan_context_exposes_implicit_labels_for_prompt_consumption() -> None:
    meme_id = BANK[5]["id"]
    state = build_character_meme_continuity([
        {"chapter": 40, "meme_usage": [{"character_id": "char_a", "meme_id": meme_id, "surface_mode": "dialogue", "transform_mode": "world_slang", "evidence": "角色用黑话回避解释"}]},
        {"chapter": 41, "meme_usage": [{"character_id": "char_a", "meme_id": meme_id, "surface_mode": "object", "transform_mode": "object_metaphor", "evidence": "角色把情绪藏进物件"}]},
    ], entries=BANK)
    context = build_plan_context(
        {"chapter": 42, "required_characters": ["char_a"], "entity_refs": {"characters": ["char_a"]}},
        {"entities": [{"id": "char_a", "kind": "character", "name": "char_a"}]},
        meme_continuity_state=state,
    )
    assert context["meme_continuity"]["characters"]
    assert context["meme_continuity"]["characters"][0]["implicit_labels"]


if __name__ == "__main__":
    test_repeated_translated_consumption_forms_provisional_label()
    test_continuity_audit_warns_on_mechanical_repetition()
    test_selected_candidate_is_not_counted_without_explicit_usage_event()
    test_text_extractor_stays_review_only()
    test_entity_plan_context_exposes_implicit_labels_for_prompt_consumption()
    print("meme_continuity=PASS")

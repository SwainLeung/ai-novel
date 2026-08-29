#!/usr/bin/env python3
"""Regression tests for naming consistency and name/entity lifecycle."""

from copy import deepcopy

from name_registry import (
    accept_name_candidates,
    build_name_context,
    build_name_generation_contract,
    load_name_registry,
    register_entity,
    register_name,
    retire_entity,
    retire_name,
    validate_name_registry,
)


REGISTRY = load_name_registry()
PROTAGONIST_ID = "character_b1f4c6f9013b"


def test_registry_covers_protagonist_supporting_characters_factions_and_forces() -> None:
    result = validate_name_registry(REGISTRY)
    assert result["status"] == "pass", result
    classes = {entity["entity_class"] for entity in REGISTRY["entities"]}
    assert {"protagonist", "supporting_character", "faction", "force"} <= classes


def test_name_generation_is_ai_ready_and_candidates_stay_separate() -> None:
    contract = build_name_generation_contract(
        "character", "supporting_character", count=8,
        style_constraints=["末世都市", "冷峻", "易于记忆"],
        required_layers=["canonical", "alias", "phonetic_candidate"],
    )
    assert contract["schema_version"] == "name-generation-v1"
    assert contract["review_required"] is True
    accepted = accept_name_candidates([
        {"value": "夜鸢", "layer": "alias", "semantic_intent": "外冷内警觉"},
    ], registry=REGISTRY)
    assert accepted["accepted"][0]["status"] == "candidate"
    assert accepted["canon_status"] == "review_required"


def test_register_and_retire_name_preserves_replacement_and_history() -> None:
    working = deepcopy(REGISTRY)
    candidate = register_name(working, PROTAGONIST_ID, "季影", "canonical", status="candidate", reason="候选真名")
    replacement_id = candidate["record"]["name_id"]
    retired = retire_name(
        candidate["registry"],
        "name_character_b1f4c6f9013b_canonical",
        reason="作者确认新称呼",
        replacement_name_id=replacement_id,
    )
    entity = next(item for item in retired["registry"]["entities"] if item["entity_id"] == PROTAGONIST_ID)
    assert next(item for item in entity["names"] if item["name_id"] == replacement_id)["status"] == "active"
    assert next(item for item in entity["names"] if item["name_id"] == "name_character_b1f4c6f9013b_canonical")["status"] == "retired"
    assert retired["registry"]["audit_log"][-1]["operation"] == "retire"
    assert validate_name_registry(retired["registry"])["status"] == "pass"


def test_register_and_retire_entity_keeps_soft_deleted_record() -> None:
    working = deepcopy(REGISTRY)
    registered = register_entity(
        working, "character_test_001", "character:测试配角", "character", "supporting_character", "测试配角", status="candidate",
    )
    retired = retire_entity(registered["registry"], "character_test_001", reason="合并角色")
    assert retired["entity"]["status"] == "retired"
    assert all(record["status"] != "active" for record in retired["entity"]["names"])
    assert retired["registry"]["audit_log"][-1]["operation"] == "retire_entity"


def test_name_context_separates_canonical_alias_and_candidates() -> None:
    context = build_name_context([PROTAGONIST_ID], REGISTRY)
    entity = context["entities"][0]
    assert entity["canonical"]["value"] == "季爽"
    assert any(item["value"] == "蚯蚓" for item in entity["active_aliases"])
    assert any(item["value"] == "一号实验体" for item in entity["candidate_names"])


if __name__ == "__main__":
    test_registry_covers_protagonist_supporting_characters_factions_and_forces()
    test_name_generation_is_ai_ready_and_candidates_stay_separate()
    test_register_and_retire_name_preserves_replacement_and_history()
    test_register_and_retire_entity_keeps_soft_deleted_record()
    test_name_context_separates_canonical_alias_and_candidates()
    print("name_registry=PASS")

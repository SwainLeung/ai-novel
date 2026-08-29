#!/usr/bin/env python3
"""Regression tests for character/setting meme bindings and near-neighbor pools."""

import json
from pathlib import Path

from meme_association import (
    load_association_registry,
    load_phonetic_entries,
    recommend_meme_candidates,
    recommend_phonetic_candidates,
    similar_phonetic_pool,
    similar_meme_pool,
    validate_association_registry,
    validate_phonetic_bank,
)
from story_variation_engine import build_variation_contract


ROOT = Path(__file__).resolve().parents[2]
BANK = json.loads((ROOT / "build" / "dict" / "meme_bank.json").read_text(encoding="utf-8"))["entries"]
REGISTRY = load_association_registry()
PHONETIC = load_phonetic_entries()


def test_binding_registry_is_preference_only() -> None:
    result = validate_association_registry(REGISTRY)
    assert result["status"] == "pass", result
    assert result["binding_count"] >= 10
    assert REGISTRY["policy"]["binding_is_preference_not_canon"] is True


def test_phonetic_bank_covers_person_place_and_event_names() -> None:
    result = validate_phonetic_bank({
        "policy": {"candidate_only": True},
        "entries": PHONETIC,
    })
    assert result["status"] == "pass", result
    assert result["entry_count"] >= 30
    assert {entry["carrier_type"] for entry in PHONETIC} == {"person_name", "place_name", "event_name"}
    assert all(entry["status"] == "candidate" for entry in PHONETIC)


def test_phonetic_recommendations_are_entity_bound() -> None:
    result = recommend_phonetic_candidates(
        {
            "entity_keys": ["character:季爽", "location:基地"],
            "meme_context": {"phonetic_carrier_types": ["person_name", "place_name"]},
        },
        entries=PHONETIC,
        limit=20,
    )
    assert result["recommendations"]
    assert {item["candidate"]["carrier_type"] for item in result["recommendations"]} <= {"person_name", "place_name"}
    assert all(item["candidate"]["entity_key"] in {"character:季爽", "location:基地"} for item in result["recommendations"])


def test_phonetic_similar_pool_is_separate_from_meme_pool() -> None:
    result = similar_phonetic_pool(PHONETIC[0]["id"], entries=PHONETIC, limit=10)
    assert result["similar_candidates"]
    assert all(item["candidate"]["id"] != PHONETIC[0]["id"] for item in result["similar_candidates"])
    assert result["canon_status"] == "review_required"


def test_character_and_setting_bindings_drive_recommendations() -> None:
    result = recommend_meme_candidates(
        {
            "entity_keys": ["character:季爽", "location:基地"],
            "meme_context": {
                "effect_tags": ["strong_contrast"],
                "genre_tags": ["系统"],
            },
        },
        entries=BANK,
        registry=REGISTRY,
        limit=20,
    )
    assert len(result["binding_context"]["bindings"]) == 2
    assert result["recommendations"]
    assert any(
        item["candidate"].get("meme_family_id") == "self_toast"
        for item in result["recommendations"]
    )
    assert result["canon_status"] == "review_required"


def test_similar_pool_returns_same_family_and_structured_neighbors() -> None:
    seed_id = BANK[5]["id"]
    result = similar_meme_pool(seed_id, entries=BANK, limit=12)
    assert result["seed_id"] == seed_id
    assert result["similar_candidates"]
    assert any(item["relation"] == "same_family_variant" for item in result["similar_candidates"])
    assert all("reasons" in item and item["candidate"].get("status") == "candidate" for item in result["similar_candidates"])


def test_variation_contract_exposes_binding_recommendations_and_similar_pool() -> None:
    contract = build_variation_contract(
        50,
        {
            "meme_context": {
                "character_names": ["季爽"],
                "setting_names": ["基地"],
                "effect_tags": ["strong_contrast"],
            }
        },
        seed=7,
    )
    association = contract["meme_association"]
    assert association["binding_context"]["bindings"]
    assert association["recommendations"]
    assert association["phonetic_candidates"]
    assert association["canon_status"] == "review_required"
    if contract["meme"]:
        assert association["similar_meme_pool"]


if __name__ == "__main__":
    test_binding_registry_is_preference_only()
    test_character_and_setting_bindings_drive_recommendations()
    test_similar_pool_returns_same_family_and_structured_neighbors()
    test_variation_contract_exposes_binding_recommendations_and_similar_pool()
    print("meme_association=PASS")

#!/usr/bin/env python3
"""Regression tests for the 1000+ semantic meme candidate bank."""

import json
from pathlib import Path

from story_variation_engine import build_variation_contract, select_meme_candidates
from validate_meme_bank import load_and_validate


ROOT = Path(__file__).resolve().parents[2]
BANK_PATH = ROOT / "build" / "dict" / "meme_bank.json"


def test_bank_has_structured_candidates() -> None:
    result = load_and_validate(BANK_PATH)
    assert result["status"] == "pass", result
    assert result["entry_count"] >= 1000
    assert result["unique_id_count"] == result["entry_count"]
    assert result["category_count"] == 20


def test_structured_filters_reduce_candidates_without_keyword_matching() -> None:
    entries = json.loads(BANK_PATH.read_text(encoding="utf-8"))["entries"]
    candidates, details = select_meme_candidates(
        {
            "meme_context": {
                "categories": ["tech_ai"],
                "genre_tags": ["系统"],
                "risk_ceiling": "medium",
            }
        },
        entries=entries,
    )
    assert candidates
    assert details["candidate_count"] == len(candidates)
    assert all(item["category"] == "tech_ai" for item in candidates)
    assert all("系统" in item["genre_tags"] for item in candidates)
    assert all(item["risk_level"] in {"low", "medium"} for item in candidates)

    effect_candidates, effect_details = select_meme_candidates(
        {"meme_context": {"effect_tags": ["awkwardness"]}},
        entries=entries,
    )
    assert effect_candidates
    assert effect_details["requested_effect_tags"] == ["awkwardness"]
    assert all("awkwardness" in item["dramatic_effect"]["effect_tags"] for item in effect_candidates)


def test_trigger_filter_is_structured_and_candidate_stays_out_of_canon() -> None:
    contract = build_variation_contract(
        9,
        {
            "meme_context": {
                "categories": ["self_mockery_failure"],
                "trigger_ids": ["failure"],
            }
        },
        seed=31,
    )
    assert contract["meme_filter"]["candidate_count"] > 0
    if contract["meme"]:
        assert contract["meme"]["status"] == "candidate"
        assert contract["meme"]["category"] == "self_mockery_failure"
        assert any(trigger["id"] == "failure" for trigger in contract["meme"]["trigger_conditions"])
    assert "canon" not in contract["meme_filter"]


if __name__ == "__main__":
    test_bank_has_structured_candidates()
    test_structured_filters_reduce_candidates_without_keyword_matching()
    test_trigger_filter_is_structured_and_candidate_stays_out_of_canon()
    print("meme_bank=PASS")

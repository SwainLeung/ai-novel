#!/usr/bin/env python3
"""Regression tests for meme density, fit and review tolerance."""

import json
from pathlib import Path

from meme_review import assess_meme_density, review_meme_consumption, score_meme_fit


ROOT = Path(__file__).resolve().parents[2]
BANK = json.loads((ROOT / "build" / "dict" / "meme_bank.json").read_text(encoding="utf-8"))["entries"]


def _row(chapter: int, meme_ids: list[str], context: dict | None = None) -> dict:
    return {
        "chapter": chapter,
        "arc_id": "arc_a",
        "volume_id": "volume_a",
        "meme_context": context or {},
        "meme_usage": [
            {
                "character_id": "char_a",
                "meme_id": meme_id,
                "surface_mode": "dialogue",
                "transform_mode": "world_slang",
                "evidence": "角色用本世界表达回应压力",
            }
            for meme_id in meme_ids
        ],
    }


def test_fit_score_uses_structured_alignment() -> None:
    meme = BANK[5]
    row = _row(1, [meme["id"]], {
        "categories": [meme["category"]],
        "trigger_ids": [meme["trigger_conditions"][0]["id"]],
        "genre_tags": [meme["genre_tags"][0]],
        "effect_tags": [meme["dramatic_effect"]["primary"]],
    })
    event = {
        "character_id": "char_a",
        "meme_family_id": meme["meme_family_id"],
        "category": meme["category"],
        "trigger_ids": [trigger["id"] for trigger in meme["trigger_conditions"]],
        "genre_tags": meme["genre_tags"],
        "effect_tags": meme["dramatic_effect"]["effect_tags"],
        "surface_mode": "dialogue",
        "transform_mode": "world_slang",
        "evidence": "角色用本世界表达回应压力",
    }
    result = score_meme_fit(event, row)
    assert result["score"] is not None
    assert result["score"] >= 0.75
    assert result["components"]["trigger_alignment"] == 1.0
    assert result["components"]["effect_alignment"] == 1.0


def test_density_reports_chapter_arc_volume_and_character_overuse() -> None:
    rows = [
        _row(1, [BANK[5]["id"], BANK[14]["id"]]),
        _row(2, [BANK[5]["id"]]),
        _row(3, [BANK[5]["id"]]),
    ]
    result = assess_meme_density(rows, entries=BANK)
    assert result["status"] == "warning"
    assert any(item["scope"] == "chapter" for item in result["violations"])
    assert any(item["scope"] == "arc" for item in result["violations"])
    assert any(item["scope"] == "volume" for item in result["violations"])
    assert any(item["scope"] == "character" for item in result["violations"])


def test_tolerance_controls_local_review_without_global_block() -> None:
    meme = BANK[5]
    row = _row(3, [meme["id"]], {
        "categories": ["daily_life"],
        "trigger_ids": ["unrelated_trigger"],
        "genre_tags": ["高武"],
    })
    result = review_meme_consumption([row], tolerance="strict", entries=BANK)
    assert result["status"] == "blocked"
    assert result["scope"] == "local_meme_review_only"
    assert result["do_not_block_global_director"] is True
    assert result["event_reviews"][0]["decision"] == "blocked"


if __name__ == "__main__":
    test_fit_score_uses_structured_alignment()
    test_density_reports_chapter_arc_volume_and_character_overuse()
    test_tolerance_controls_local_review_without_global_block()
    print("meme_review=PASS")

#!/usr/bin/env python3
"""Deterministic structural validation for the semantic meme candidate bank."""

from __future__ import annotations

import json
from typing import Any

from project_artifact_paths import creative_artifact_path


REQUIRED_FIELDS = {
    "id", "label", "meme_family_id", "category", "subcategories", "genre_tags", "context_id", "dramatic_effect", "trigger_conditions", "emotion",
    "narrative_function", "transforms", "suitable_contexts", "avoid_contexts",
    "risk_level", "max_per_chapter", "source_period", "source", "status",
}
VALID_RISKS = {"low", "medium", "high"}
VALID_STATUSES = {"candidate", "active", "retired"}
VALID_EFFECT_INTENSITIES = {"light", "medium", "strong"}


def validate_meme_bank(data: dict[str, Any], minimum_entries: int = 1000) -> dict[str, Any]:
    errors: list[str] = []
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return {"status": "error", "errors": ["entries must be a list"], "entry_count": 0}
    if len(entries) < minimum_entries:
        errors.append(f"entry count {len(entries)} is below minimum {minimum_entries}")
    ids: set[str] = set()
    categories = set(data.get("categories", []))
    catalog_ids = {item.get("id") for item in data.get("category_catalog", []) if isinstance(item, dict)}
    if categories != catalog_ids:
        errors.append("categories and category_catalog ids must match")
    for position, entry in enumerate(entries):
        prefix = f"entry[{position}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        missing = sorted(REQUIRED_FIELDS - set(entry))
        if missing:
            errors.append(f"{prefix} missing {', '.join(missing)}")
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id:
            errors.append(f"{prefix} has invalid id")
        elif entry_id in ids:
            errors.append(f"duplicate id: {entry_id}")
        else:
            ids.add(entry_id)
        if not isinstance(entry.get("meme_family_id"), str) or not entry.get("meme_family_id"):
            errors.append(f"{prefix} needs meme_family_id")
        if entry.get("category") not in categories:
            errors.append(f"{prefix} category is not declared")
        if not isinstance(entry.get("subcategories"), list) or not entry.get("subcategories"):
            errors.append(f"{prefix} needs at least one subcategory")
        if not isinstance(entry.get("genre_tags"), list) or not entry.get("genre_tags"):
            errors.append(f"{prefix} needs at least one genre tag")
        effect = entry.get("dramatic_effect")
        if not isinstance(effect, dict) or not effect.get("primary") or not isinstance(effect.get("effect_tags"), list) or not effect.get("effect_tags") or effect.get("primary") not in effect.get("effect_tags", []) or effect.get("intensity") not in VALID_EFFECT_INTENSITIES or not isinstance(effect.get("recommended_delivery"), list) or not effect.get("recommended_delivery"):
            errors.append(f"{prefix} has malformed dramatic_effect")
        triggers = entry.get("trigger_conditions")
        if not isinstance(triggers, list) or not triggers:
            errors.append(f"{prefix} needs structured trigger_conditions")
        elif any(not isinstance(trigger, dict) or not trigger.get("id") or not trigger.get("description") for trigger in triggers):
            errors.append(f"{prefix} has malformed trigger_conditions")
        for field in ("transforms", "narrative_function", "suitable_contexts", "avoid_contexts"):
            if not isinstance(entry.get(field), list) or not entry.get(field):
                errors.append(f"{prefix} needs non-empty {field}")
        if entry.get("risk_level") not in VALID_RISKS:
            errors.append(f"{prefix} has invalid risk_level")
        if not isinstance(entry.get("max_per_chapter"), int) or entry["max_per_chapter"] < 1:
            errors.append(f"{prefix} has invalid max_per_chapter")
        if entry.get("status") not in VALID_STATUSES:
            errors.append(f"{prefix} has invalid status")
    policy = data.get("policy", {})
    if policy.get("candidate_never_enters_canon_automatically") is not True:
        errors.append("policy must forbid automatic canon insertion")
    return {
        "status": "pass" if not errors else "error",
        "entry_count": len(entries),
        "unique_id_count": len(ids),
        "category_count": len(categories),
        "errors": errors,
    }


def load_and_validate(path: Path, minimum_entries: int = 1000) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "error", "errors": [str(exc)], "entry_count": 0}
    return validate_meme_bank(data, minimum_entries)


if __name__ == "__main__":
    bank_path = creative_artifact_path("meme_bank.json", "meme_bank")
    result = load_and_validate(bank_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["status"] == "pass" else 1)

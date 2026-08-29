#!/usr/bin/env python3
"""Track sustained meme consumption as provisional character texture.

The module consumes explicit, structured ``meme_usage`` evidence only. A meme
selected by a variation contract is still a candidate and does not count as a
character habit until the draft pipeline binds it to a character and a scene
surface.
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from project_artifact_paths import creative_artifact_path

SCHEMA_VERSION = "meme-continuity-v1"
REJECTED_STATUSES = {"rejected", "discarded", "not_used"}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _string_list(value: Any) -> list[str]:
    return [_text(item) for item in _as_list(value) if _text(item)]


def _load_meme_bank() -> list[dict[str, Any]]:
    path = creative_artifact_path("meme_bank.json", "meme_bank")
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [item for item in data.get("entries", []) if isinstance(item, dict)]


def _meme_index(entries: Optional[list[dict[str, Any]]] = None) -> dict[str, dict[str, Any]]:
    return {
        _text(item.get("id")): item
        for item in (entries if entries is not None else _load_meme_bank())
        if _text(item.get("id"))
    }


def suggest_meme_usage_candidates(
    chapter: int,
    body: str,
    *,
    entries: Optional[list[dict[str, Any]]] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    """Suggest review-only meme events from prose evidence.

    This never assigns a character, increments continuity state, or promotes a
    phrase to canon. AI or human review must confirm semantic function and
    character binding before creating a real ``meme_usage`` event.
    """
    text = _text(body)
    bank = entries if entries is not None else _load_meme_bank()
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in bank:
        meme_id = _text(entry.get("id"))
        if not meme_id or meme_id in seen:
            continue
        terms = []
        for value in (_text(entry.get("label")), _text(entry.get("source_seed"))):
            if value and len(value) >= 2 and value not in terms:
                terms.append(value)
        matched = next((term for term in terms if term in text), "")
        if not matched:
            continue
        position = text.find(matched)
        candidates.append({
            "chapter": int(chapter),
            "meme_id": meme_id,
            "meme_family_id": _text(entry.get("meme_family_id")) or meme_id,
            "matched_term": matched,
            "evidence_excerpt": text[max(0, position - 30): position + len(matched) + 50],
            "character_id": None,
            "status": "candidate",
            "confidence": 0.2,
            "requires_ai_confirmation": True,
            "requires_human_review": True,
            "do_not_promote_automatically": True,
            "reason": "正文命中候选表达，尚未确认语义功能、角色绑定或是否为普通用语",
        })
        seen.add(meme_id)
        if len(candidates) >= max(1, int(limit)):
            break
    return {
        "schema_version": "meme-extraction-candidates-v1",
        "chapter": int(chapter),
        "candidate_count": len(candidates),
        "candidates": candidates,
        "status": "review_required" if candidates else "none",
        "auto_promote_to_meme_usage": False,
        "auto_promote_to_canon": False,
    }


def _event_rows(row: Dict[str, Any]) -> Iterable[dict[str, Any]]:
    raw = row.get("meme_usage")
    for item in _as_list(raw):
        if isinstance(item, dict):
            yield item


def extract_meme_usage_events(
    rows: list[Dict[str, Any]],
    *,
    entries: Optional[list[dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Normalize explicit draft evidence without inferring character habits."""
    index = _meme_index(entries)
    events: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []
    for row in sorted((item for item in rows if isinstance(item, dict)), key=lambda item: int(item.get("chapter", 0) or 0)):
        chapter = int(row.get("chapter", 0) or 0)
        for position, raw in enumerate(_event_rows(row)):
            status = _text(raw.get("status") or "candidate")
            if status in REJECTED_STATUSES or raw.get("used") is False:
                continue
            character_id = _text(raw.get("character_id"))
            meme_id = _text(raw.get("meme_id"))
            prefix = f"chapter {chapter} meme_usage[{position}]"
            if not character_id:
                errors.append(f"{prefix}: missing character_id; cannot form a character label")
                continue
            if not meme_id:
                errors.append(f"{prefix}: missing meme_id")
                continue
            meme = index.get(meme_id)
            if not meme:
                errors.append(f"{prefix}: unknown meme_id {meme_id}")
                continue
            family_id = _text(raw.get("meme_family_id")) or _text(meme.get("meme_family_id")) or meme_id
            event = {
                "chapter": chapter,
                "character_id": character_id,
                "meme_id": meme_id,
                "meme_family_id": family_id,
                "label": _text(meme.get("label")),
                "source_seed": _text(meme.get("source_seed")) or _text(meme.get("label")),
                "category": _text(meme.get("category")),
                "subcategories": _string_list(meme.get("subcategories")),
                "genre_tags": _string_list(meme.get("genre_tags")),
                "dramatic_effect": deepcopy(meme.get("dramatic_effect", {})) if isinstance(meme.get("dramatic_effect"), dict) else {},
                "effect_tags": _string_list((meme.get("dramatic_effect") or {}).get("effect_tags")) if isinstance(meme.get("dramatic_effect"), dict) else [],
                "primary_effect": _text((meme.get("dramatic_effect") or {}).get("primary")) if isinstance(meme.get("dramatic_effect"), dict) else "",
                "trigger_ids": [
                    _text(trigger.get("id"))
                    for trigger in _as_list(meme.get("trigger_conditions"))
                    if isinstance(trigger, dict) and _text(trigger.get("id"))
                ],
                "risk_level": _text(meme.get("risk_level")) or "medium",
                "emotion": _text(meme.get("emotion")),
                "narrative_function": _string_list(meme.get("narrative_function")),
                "surface_mode": _text(raw.get("surface_mode")) or "untyped_surface",
                "transform_mode": _text(raw.get("transform_mode")) or "untyped_transform",
                "observed_by": _string_list(raw.get("observed_by")),
                "evidence": _text(raw.get("evidence")),
                "status": status,
                "arc_id": _text(row.get("arc_id") or row.get("arc")) or "unassigned",
                "volume_id": _text(row.get("volume_id") or row.get("volume")) or "unassigned",
            }
            if not event["evidence"]:
                warnings.append(f"{prefix}: missing evidence; label confidence is reduced")
            events.append(event)
    return {"events": events, "errors": errors, "warnings": warnings}


def _profile(character_id: str) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "character_id": character_id,
        "usage_count": 0,
        "first_chapter": None,
        "last_chapter": None,
        "family_profiles": {},
        "implicit_labels": [],
        "continuity_signals": [],
        "canon_status": "provisional",
    }


def _family_profile(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "meme_family_id": event["meme_family_id"],
        "source_seed": event["source_seed"],
        "representative_meme_ids": [],
        "representative_labels": [],
        "emotion_functions": [],
        "narrative_functions": [],
        "effect_tags": [],
        "primary_effects": [],
        "effect_intensities": [],
        "chapters": [],
        "use_count": 0,
        "last_chapter": None,
        "consecutive_chapters": 0,
        "max_consecutive_chapters": 0,
        "surface_modes": {},
        "transform_modes": {},
        "observed_by": [],
        "evidence_count": 0,
        "statuses": [],
    }


def _add_count(mapping: dict[str, int], value: str) -> None:
    if value:
        mapping[value] = mapping.get(value, 0) + 1


def _refresh_label(profile: dict[str, Any], family: dict[str, Any]) -> dict[str, Any]:
    chapters = sorted(set(int(chapter) for chapter in family.get("chapters", [])))
    use_count = int(family.get("use_count", 0))
    distinct_chapters = len(chapters)
    transform_count = len(family.get("transform_modes", {}))
    max_run = int(family.get("max_consecutive_chapters", 0))
    if distinct_chapters >= 3 or (distinct_chapters >= 2 and transform_count >= 2 and max_run >= 2):
        maturity = "established"
    elif distinct_chapters >= 2 or use_count >= 2:
        maturity = "emerging"
    else:
        maturity = "incidental"
    confidence = min(0.95, round(0.2 * min(use_count, 3) + 0.1 * min(distinct_chapters, 3) + 0.1 * min(transform_count, 2), 2))
    emotion = _text((family.get("emotion_functions") or ["特定情绪"]) [0])
    guidance = (
        "把这个功能保留为人物纹理，后续优先更换载体、语气或世界内隐喻，不必每章显性消费。"
        if maturity == "established"
        else "继续观察是否跨章节复现；下一次应让角色或后果回应，避免只重复标签。"
    )
    return {
        "label_id": f"implicit_meme_texture_{profile['character_id']}_{family['meme_family_id']}",
        "meme_family_id": family["meme_family_id"],
        "semantic_label": f"在{emotion}时倾向用转译后的表达处理场面",
        "maturity": maturity,
        "confidence": confidence,
        "evidence_chapters": chapters,
        "use_count": use_count,
        "continuity": {
            "distinct_chapters": distinct_chapters,
            "max_consecutive_chapters": max_run,
            "surface_modes": sorted(family.get("surface_modes", {})),
            "transform_modes": sorted(family.get("transform_modes", {})),
            "effect_tags": family.get("effect_tags", []),
            "primary_effects": family.get("primary_effects", []),
        },
        "continuation_guidance": guidance,
        "canon_status": "review_required",
    }


def build_character_meme_continuity(
    rows: list[Dict[str, Any]],
    *,
    previous_state: Optional[Dict[str, Any]] = None,
    entries: Optional[list[dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Build per-character implicit labels from explicit chapter evidence."""
    extracted = extract_meme_usage_events(rows, entries=entries)
    state = deepcopy(previous_state) if isinstance(previous_state, dict) else {}
    profiles = state.setdefault("characters", {})
    for event in extracted["events"]:
        character_id = event["character_id"]
        profile = profiles.setdefault(character_id, _profile(character_id))
        family_id = event["meme_family_id"]
        family = profile.setdefault("family_profiles", {}).setdefault(family_id, _family_profile(event))
        previous_chapter = family.get("last_chapter")
        family["use_count"] = int(family.get("use_count", 0)) + 1
        family["chapters"] = sorted(set([*family.get("chapters", []), event["chapter"]]))
        family["last_chapter"] = event["chapter"]
        family["consecutive_chapters"] = int(family.get("consecutive_chapters", 0)) + 1 if previous_chapter == event["chapter"] - 1 else 1
        family["max_consecutive_chapters"] = max(int(family.get("max_consecutive_chapters", 0)), family["consecutive_chapters"])
        if event["meme_id"] not in family["representative_meme_ids"]:
            family["representative_meme_ids"].append(event["meme_id"])
        if event["label"] and event["label"] not in family["representative_labels"]:
            family["representative_labels"].append(event["label"])
        if event["emotion"] and event["emotion"] not in family["emotion_functions"]:
            family["emotion_functions"].append(event["emotion"])
        for value in event["narrative_function"]:
            if value not in family["narrative_functions"]:
                family["narrative_functions"].append(value)
        for value in event.get("effect_tags", []):
            if value not in family["effect_tags"]:
                family["effect_tags"].append(value)
        if event.get("primary_effect") and event["primary_effect"] not in family["primary_effects"]:
            family["primary_effects"].append(event["primary_effect"])
        effect_intensity = event.get("dramatic_effect", {}).get("intensity") if isinstance(event.get("dramatic_effect"), dict) else ""
        if effect_intensity and effect_intensity not in family["effect_intensities"]:
            family["effect_intensities"].append(effect_intensity)
        _add_count(family["surface_modes"], event["surface_mode"])
        _add_count(family["transform_modes"], event["transform_mode"])
        for observer in event["observed_by"]:
            if observer not in family["observed_by"]:
                family["observed_by"].append(observer)
        if event["evidence"]:
            family["evidence_count"] = int(family.get("evidence_count", 0)) + 1
        if event["status"] not in family["statuses"]:
            family["statuses"].append(event["status"])
        profile["usage_count"] = int(profile.get("usage_count", 0)) + 1
        profile["first_chapter"] = event["chapter"] if profile.get("first_chapter") is None else min(profile["first_chapter"], event["chapter"])
        profile["last_chapter"] = event["chapter"] if profile.get("last_chapter") is None else max(profile["last_chapter"], event["chapter"])

    for character_id, profile in profiles.items():
        labels = [_refresh_label(profile, family) for family in profile.get("family_profiles", {}).values()]
        profile["implicit_labels"] = sorted(labels, key=lambda item: (-item["use_count"], item["label_id"]))
        profile["continuity_signals"] = [
            {
                "meme_family_id": family["meme_family_id"],
                "signal": "adjacent_chapter_recurrence",
                "chapters": family["chapters"][-3:],
            }
            for family in profile.get("family_profiles", {}).values()
            if int(family.get("max_consecutive_chapters", 0)) >= 2
        ]
        profile["canon_status"] = "provisional"
    return {
        "schema_version": SCHEMA_VERSION,
        "characters": profiles,
        "events": extracted["events"],
        "event_count": len(extracted["events"]),
        "character_count": len(profiles),
        "errors": extracted["errors"],
        "warnings": extracted["warnings"],
    }


def build_meme_continuity_context(
    character_ids: list[str],
    continuity_state: Optional[Dict[str, Any]],
    *,
    max_labels: int = 5,
) -> Dict[str, Any]:
    """Return prompt-safe, provisional texture for the requested characters."""
    characters = continuity_state.get("characters", {}) if isinstance(continuity_state, dict) else {}
    result = []
    for character_id in character_ids:
        profile = characters.get(character_id)
        if not isinstance(profile, dict):
            continue
        result.append({
            "character_id": character_id,
            "implicit_labels": [
                label for label in profile.get("implicit_labels", [])
                if label.get("maturity") in {"emerging", "established"}
            ][:max_labels],
            "recent_family_ids": [
                family.get("meme_family_id")
                for family in sorted(
                    profile.get("family_profiles", {}).values(),
                    key=lambda item: int(item.get("last_chapter") or 0),
                    reverse=True,
                )
                if family.get("last_chapter") is not None
            ][:3],
            "rule": "保留语义功能，优先换用转译载体；候选梗不自动成为 canon 或固定口头禅。",
        })
    return {"schema_version": SCHEMA_VERSION, "characters": result}


def validate_meme_continuity(
    rows: list[Dict[str, Any]],
    *,
    max_consecutive_chapters: int = 2,
    max_same_family_in_window: int = 3,
    window: int = 6,
    entries: Optional[list[dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Audit repetition without blocking the global novel pipeline."""
    extracted = extract_meme_usage_events(rows, entries=entries)
    errors = list(extracted["errors"])
    warnings = list(extracted["warnings"])
    by_chapter: dict[int, set[str]] = {}
    by_character_family: dict[tuple[str, str], list[int]] = {}
    for event in extracted["events"]:
        chapter = event["chapter"]
        by_chapter.setdefault(chapter, set()).add(event["meme_family_id"])
        key = (event["character_id"], event["meme_family_id"])
        by_character_family.setdefault(key, []).append(chapter)
    for chapter, families in sorted(by_chapter.items()):
        if len(families) > 1:
            warnings.append(f"chapter {chapter}: more than one meme family consumed")
    for (character_id, family_id), chapters in by_character_family.items():
        ordered = sorted(chapters)
        run = 1
        max_run = 1
        for previous, current in zip(ordered, ordered[1:]):
            run = run + 1 if current == previous + 1 else 1
            max_run = max(max_run, run)
        if max_run > max_consecutive_chapters:
            warnings.append(f"{character_id}/{family_id}: repeated across {max_run} adjacent chapters")
        for end in ordered:
            recent = [chapter for chapter in ordered if end - window + 1 <= chapter <= end]
            if len(recent) > max_same_family_in_window:
                warnings.append(f"{character_id}/{family_id}: {len(recent)} uses inside {window}-chapter window ending {end}")
                break
    return {
        "status": "error" if errors else "warning" if warnings else "pass",
        "event_count": len(extracted["events"]),
        "character_count": len(by_character_family),
        "errors": errors,
        "warnings": warnings,
        "limits": {
            "max_consecutive_chapters": max_consecutive_chapters,
            "max_same_family_in_window": max_same_family_in_window,
            "window": window,
        },
    }

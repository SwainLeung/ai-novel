#!/usr/bin/env python3
"""Review contracts for meme density, story fit and tolerance levels."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Optional

from meme_continuity import extract_meme_usage_events
from project_artifact_paths import creative_artifact_path


DEFAULT_POLICY = {
    "density_policy": {
        "chapter": {"max_events": 1, "max_families": 1},
        "arc": {"max_events": 5, "max_chapter_ratio": 0.35},
        "volume": {"max_events": 35, "max_chapter_ratio": 0.25},
        "character": {"max_events_per_10_chapters": 3},
    },
    "fit_policy": {
        "weights": {
            "trigger_alignment": 0.30,
            "character_continuity": 0.20,
            "genre_alignment": 0.15,
            "category_alignment": 0.10,
            "effect_alignment": 0.15,
            "translation_evidence": 0.10,
        },
    },
    "review_tolerance": {
        "strict": {"min_fit_score": 0.75, "max_density_overage": 0, "unknown_fit_is_review": True},
        "balanced": {"min_fit_score": 0.55, "max_density_overage": 1, "unknown_fit_is_review": True},
        "lenient": {"min_fit_score": 0.40, "max_density_overage": 2, "unknown_fit_is_review": False},
        "default": "balanced",
    },
}


def _load_policy() -> dict[str, Any]:
    path = creative_artifact_path("meme_bank.json", "meme_bank")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        policy = data.get("policy", {})
        return {**DEFAULT_POLICY, **policy}
    except (OSError, json.JSONDecodeError):
        return DEFAULT_POLICY


def _string_set(value: Any) -> set[str]:
    if not isinstance(value, (list, tuple, set)):
        return set()
    return {str(item) for item in value if isinstance(item, str) and item}


def resolve_tolerance(name: Optional[str], policy: Optional[dict[str, Any]] = None) -> tuple[str, dict[str, Any]]:
    policy = policy or _load_policy()
    settings = policy.get("review_tolerance", {})
    selected = name if isinstance(name, str) and name in settings else settings.get("default", "balanced")
    return selected, settings.get(selected, DEFAULT_POLICY["review_tolerance"]["balanced"])


def _row_groups(rows: list[Dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {
        int(row.get("chapter", 0) or 0): row
        for row in rows
        if isinstance(row, dict)
    }


def assess_meme_density(
    rows: list[Dict[str, Any]],
    *,
    policy: Optional[dict[str, Any]] = None,
    entries: Optional[list[dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Measure chapter, arc, volume and character consumption density."""
    policy = policy or _load_policy()
    extracted = extract_meme_usage_events(rows, entries=entries)
    events = extracted["events"]
    row_map = _row_groups(rows)
    chapters = sorted(row_map)
    limits = policy.get("density_policy", DEFAULT_POLICY["density_policy"])
    violations: list[dict[str, Any]] = []
    chapter_counts: dict[int, int] = defaultdict(int)
    chapter_families: dict[int, set[str]] = defaultdict(set)
    arcs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    volumes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    characters: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        chapter = int(event["chapter"])
        chapter_counts[chapter] += 1
        chapter_families[chapter].add(event["meme_family_id"])
        arcs[event["arc_id"]].append(event)
        volumes[event["volume_id"]].append(event)
        characters[event["character_id"]].append(event)

    chapter_limit = limits.get("chapter", {})
    for chapter in sorted(set(chapter_counts) | set(chapter_families)):
        if chapter_counts[chapter] > int(chapter_limit.get("max_events", 1)):
            violations.append({"scope": "chapter", "key": chapter, "metric": "events", "observed": chapter_counts[chapter], "limit": chapter_limit.get("max_events", 1), "overage": chapter_counts[chapter] - chapter_limit.get("max_events", 1)})
        if len(chapter_families[chapter]) > int(chapter_limit.get("max_families", 1)):
            violations.append({"scope": "chapter", "key": chapter, "metric": "families", "observed": len(chapter_families[chapter]), "limit": chapter_limit.get("max_families", 1), "overage": len(chapter_families[chapter]) - chapter_limit.get("max_families", 1)})

    for scope, groups, limit_key in (("arc", arcs, "arc"), ("volume", volumes, "volume")):
        scope_limit = limits.get(limit_key, {})
        for key, grouped in groups.items():
            observed = len(grouped)
            group_chapters = {int(event["chapter"]) for event in grouped}
            chapter_count = len(group_chapters) or 1
            ratio = observed / chapter_count
            max_events = int(scope_limit.get("max_events", 999999))
            max_ratio = float(scope_limit.get("max_chapter_ratio", 999999))
            if observed > max_events:
                violations.append({"scope": scope, "key": key, "metric": "events", "observed": observed, "limit": max_events, "overage": observed - max_events})
            if ratio > max_ratio:
                violations.append({"scope": scope, "key": key, "metric": "chapter_ratio", "observed": round(ratio, 3), "limit": max_ratio, "overage": round(ratio - max_ratio, 3)})

    character_limit = limits.get("character", {})
    max_per_ten = float(character_limit.get("max_events_per_10_chapters", 999999))
    for character_id, grouped in characters.items():
        group_chapters = sorted({int(event["chapter"]) for event in grouped})
        span = max(group_chapters) - min(group_chapters) + 1 if group_chapters else 1
        per_ten = len(grouped) / max(span / 10, 1)
        if per_ten > max_per_ten:
            violations.append({"scope": "character", "key": character_id, "metric": "events_per_10_chapters", "observed": round(per_ten, 3), "limit": max_per_ten, "overage": round(per_ten - max_per_ten, 3)})
    return {
        "status": "warning" if violations else "pass",
        "event_count": len(events),
        "chapter_count": len(chapters),
        "chapters_with_meme": len(chapter_counts),
        "chapter_density": round(len(events) / max(len(chapters), 1), 3),
        "violations": violations,
        "limits": limits,
    }


def score_meme_fit(
    event: dict[str, Any],
    row: Dict[str, Any],
    *,
    continuity_state: Optional[Dict[str, Any]] = None,
    policy: Optional[dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Score only structured alignment; no raw prose keyword matching."""
    policy = policy or _load_policy()
    context = row.get("meme_context") if isinstance(row.get("meme_context"), dict) else {}
    requested_categories = _string_set(context.get("categories"))
    requested_subcategories = _string_set(context.get("subcategories"))
    requested_triggers = _string_set(context.get("trigger_ids"))
    requested_genres = _string_set(context.get("genre_tags"))
    requested_effects = _string_set(context.get("effect_tags") or context.get("dramatic_effects"))
    components: dict[str, Optional[float]] = {
        "trigger_alignment": None if not requested_triggers else float(bool(requested_triggers.intersection(event.get("trigger_ids", [])))),
        "category_alignment": None if not requested_categories else float(event.get("category") in requested_categories),
        "genre_alignment": None if not requested_genres else float(bool(requested_genres.intersection(event.get("genre_tags", [])))),
        "effect_alignment": None if not requested_effects else float(bool(requested_effects.intersection(event.get("effect_tags", [])))),
        "translation_evidence": 1.0 if event.get("evidence") and event.get("surface_mode") != "untyped_surface" and event.get("transform_mode") != "untyped_transform" else 0.0,
        "character_continuity": None,
    }
    characters = continuity_state.get("characters", {}) if isinstance(continuity_state, dict) else {}
    profile = characters.get(event.get("character_id")) if isinstance(characters, dict) else None
    if isinstance(profile, dict):
        family_profiles = profile.get("family_profiles", {})
        components["character_continuity"] = 1.0 if event.get("meme_family_id") in family_profiles else 0.5
    weights = policy.get("fit_policy", {}).get("weights", DEFAULT_POLICY["fit_policy"]["weights"])
    known = {key: value for key, value in components.items() if value is not None and key in weights}
    denominator = sum(float(weights[key]) for key in known)
    score = round(sum(float(weights[key]) * float(value) for key, value in known.items()) / denominator, 3) if denominator else None
    return {
        "score": score,
        "components": components,
        "known_component_count": len(known),
        "unknown_component_count": len(components) - len(known),
        "requested_context": {
            "categories": sorted(requested_categories),
            "subcategories": sorted(requested_subcategories),
            "trigger_ids": sorted(requested_triggers),
            "genre_tags": sorted(requested_genres),
            "effect_tags": sorted(requested_effects),
        },
    }


def review_meme_consumption(
    rows: list[Dict[str, Any]],
    *,
    tolerance: Optional[str] = None,
    continuity_state: Optional[Dict[str, Any]] = None,
    policy: Optional[dict[str, Any]] = None,
    entries: Optional[list[dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Return local review decisions for density and fit."""
    policy = policy or _load_policy()
    tolerance_name, tolerance_config = resolve_tolerance(tolerance, policy)
    extracted = extract_meme_usage_events(rows, entries=entries)
    row_map = _row_groups(rows)
    min_fit = float(tolerance_config.get("min_fit_score", 0.55))
    event_reviews: list[dict[str, Any]] = []
    for event in extracted["events"]:
        fit = score_meme_fit(event, row_map.get(event["chapter"], {}), continuity_state=continuity_state, policy=policy)
        score = fit["score"]
        if score is None:
            decision = "review" if tolerance_config.get("unknown_fit_is_review", True) else "pass"
            reason = "缺少结构化剧情/题材上下文，无法完整计算契合度"
        elif score < min_fit - 0.2:
            decision = "blocked"
            reason = f"契合度 {score} 明显低于审核下限 {min_fit}"
        elif score < min_fit:
            decision = "review"
            reason = f"契合度 {score} 低于审核下限 {min_fit}"
        else:
            decision = "pass"
            reason = "结构化剧情、角色或转译证据达到当前容忍度"
        event_reviews.append({"chapter": event["chapter"], "character_id": event["character_id"], "meme_family_id": event["meme_family_id"], "fit": fit, "decision": decision, "reason": reason})

    density = assess_meme_density(rows, policy=policy, entries=entries)
    density_reviews = []
    for violation in density["violations"]:
        overage = float(violation["overage"])
        allowed = float(tolerance_config.get("max_density_overage", 0))
        decision = "pass" if overage <= allowed else "review"
        if decision == "review" and tolerance_name == "strict" and overage > allowed + 1:
            decision = "blocked"
        density_reviews.append({**violation, "decision": decision, "reason": f"{violation['scope']} 层级密度超过 {violation['metric']} 上限"})

    all_decisions = [item["decision"] for item in event_reviews] + [item["decision"] for item in density_reviews]
    status = "blocked" if "blocked" in all_decisions or extracted["errors"] else "review" if "review" in all_decisions or extracted["warnings"] else "pass"
    return {
        "schema_version": "meme-review-v1",
        "status": status,
        "tolerance": tolerance_name,
        "tolerance_config": tolerance_config,
        "event_reviews": event_reviews,
        "density": density,
        "density_reviews": density_reviews,
        "errors": extracted["errors"],
        "warnings": extracted["warnings"],
        "scope": "local_meme_review_only",
        "do_not_block_global_director": True,
    }

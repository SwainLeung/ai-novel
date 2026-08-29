#!/usr/bin/env python3
"""Bind memes to characters/settings and recommend structured near-neighbors."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from project_artifact_paths import creative_artifact_path

SCHEMA_VERSION = "meme-association-v1"
PHONETIC_TYPES = {"person_name", "place_name", "event_name"}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


def _strings(value: Any) -> set[str]:
    return {_text(item) for item in _list(value) if _text(item)}


def load_association_registry(path: Optional[Path] = None) -> dict[str, Any]:
    path = path or creative_artifact_path("meme_bindings.json", "meme_bindings")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": "meme-bindings-empty", "character_bindings": [], "setting_bindings": []}
    return data if isinstance(data, dict) else {"character_bindings": [], "setting_bindings": []}


def load_meme_entries(path: Optional[Path] = None) -> list[dict[str, Any]]:
    path = path or creative_artifact_path("meme_bank.json", "meme_bank")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [item for item in data.get("entries", []) if isinstance(item, dict)]


def load_phonetic_entries(path: Optional[Path] = None) -> list[dict[str, Any]]:
    path = path or creative_artifact_path("phonetic_pun_bank.json", "phonetic_pun_bank")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [item for item in data.get("entries", []) if isinstance(item, dict)]


def build_binding_context(
    entity_keys: list[str],
    *,
    registry: Optional[dict[str, Any]] = None,
    continuity_state: Optional[dict[str, Any]] = None,
    character_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Merge character and setting preferences without promoting them to canon."""
    registry = registry or load_association_registry()
    requested = _strings(entity_keys)
    bindings = []
    for scope, group in (("character", "character_bindings"), ("setting", "setting_bindings")):
        for raw_item in registry.get(group, []):
            if isinstance(raw_item, dict) and raw_item.get("entity_key") in requested:
                item = dict(raw_item)
                item["binding_scope"] = scope
                bindings.append(item)
    preferred_families: set[str] = set()
    preferred_categories: set[str] = set()
    preferred_effects: set[str] = set()
    avoid_effects: set[str] = set()
    setting_tags: set[str] = set()
    for item in bindings:
        preferred_families.update(_strings(item.get("preferred_family_ids")))
        preferred_categories.update(_strings(item.get("preferred_categories")))
        preferred_effects.update(_strings(item.get("preferred_effects")))
        avoid_effects.update(_strings(item.get("avoid_effects")))
        setting_tags.update(_strings(item.get("setting_tags")))
    labels = []
    characters = continuity_state.get("characters", {}) if isinstance(continuity_state, dict) else {}
    for entity_key in requested:
        profile = characters.get(entity_key)
        if isinstance(profile, dict):
            labels.extend(profile.get("implicit_labels", []))
    for character_id in _strings(character_ids):
        profile = characters.get(character_id)
        if isinstance(profile, dict):
            labels.extend(profile.get("implicit_labels", []))
    for label in labels:
        continuity = label.get("continuity", {}) if isinstance(label, dict) else {}
        preferred_effects.update(_strings(continuity.get("effect_tags")))
    return {
        "schema_version": SCHEMA_VERSION,
        "entity_keys": sorted(requested),
        "bindings": bindings,
        "preferred_family_ids": sorted(preferred_families),
        "preferred_categories": sorted(preferred_categories),
        "preferred_effects": sorted(preferred_effects),
        "avoid_effects": sorted(avoid_effects),
        "setting_tags": sorted(setting_tags),
        "binding_is_preference": True,
        "canon_status": "review_required",
    }


def _entry_effects(entry: dict[str, Any]) -> set[str]:
    effect = entry.get("dramatic_effect") if isinstance(entry.get("dramatic_effect"), dict) else {}
    return _strings(effect.get("effect_tags"))


def _entry_primary_effect(entry: dict[str, Any]) -> str:
    effect = entry.get("dramatic_effect") if isinstance(entry.get("dramatic_effect"), dict) else {}
    return _text(effect.get("primary"))


def _trigger_ids(entry: dict[str, Any]) -> set[str]:
    return {
        _text(item.get("id"))
        for item in _list(entry.get("trigger_conditions"))
        if isinstance(item, dict) and _text(item.get("id"))
    }


def _candidate_score(entry: dict[str, Any], query: dict[str, Any], binding: dict[str, Any]) -> tuple[float, list[str]]:
    context = query.get("meme_context") if isinstance(query.get("meme_context"), dict) else {}
    categories = _strings(context.get("categories")) | _strings(binding.get("preferred_categories"))
    effects = _strings(context.get("effect_tags") or context.get("dramatic_effects")) | _strings(binding.get("preferred_effects"))
    triggers = _strings(context.get("trigger_ids"))
    genres = _strings(context.get("genre_tags"))
    avoid_families = _strings(context.get("avoid_family_ids"))
    family_id = _text(entry.get("meme_family_id"))
    entry_effects = _entry_effects(entry)
    score = 0.0
    reasons: list[str] = []
    if family_id in _strings(binding.get("preferred_family_ids")):
        score += 12
        scopes = {
            item.get("binding_scope")
            for item in binding.get("bindings", [])
            if family_id in _strings(item.get("preferred_family_ids"))
        }
        scope_label = "人物绑定梗族" if scopes == {"character"} else "设定绑定梗族" if scopes == {"setting"} else "人物/设定共同绑定梗族"
        reasons.append(scope_label)
    if categories and entry.get("category") in categories:
        score += 2
        reasons.append("分类契合")
    effect_overlap = effects.intersection(entry_effects)
    if effect_overlap:
        score += 3 * min(len(effect_overlap), 2)
        reasons.append(f"戏剧效果相近:{','.join(sorted(effect_overlap))}")
    trigger_overlap = triggers.intersection(_trigger_ids(entry))
    if trigger_overlap:
        score += 3
        reasons.append("触发条件相近")
    if genres and genres.intersection(_strings(entry.get("genre_tags"))):
        score += 1
        reasons.append("题材适配")
    if family_id in avoid_families:
        score -= 5
        reasons.append("近期梗族，降低机械复用")
    if _entry_effects(entry).intersection(_strings(binding.get("avoid_effects"))):
        score -= 4
        reasons.append("命中人物/设定避用效果")
    if not reasons:
        reasons.append("结构化近邻候选")
    return score, reasons


def recommend_meme_candidates(
    query: dict[str, Any],
    *,
    entries: Optional[list[dict[str, Any]]] = None,
    registry: Optional[dict[str, Any]] = None,
    continuity_state: Optional[dict[str, Any]] = None,
    limit: int = 12,
) -> dict[str, Any]:
    """Recommend candidates from bindings, implicit labels and story context."""
    entries = entries if entries is not None else load_meme_entries()
    entity_keys = [*_strings(query.get("entity_keys")), *[f"character:{value}" for value in _strings(query.get("character_names"))], *[f"location:{value}" for value in _strings(query.get("setting_names"))]]
    binding = build_binding_context(
        entity_keys,
        registry=registry,
        continuity_state=continuity_state,
        character_ids=[_text(value) for value in _list(query.get("character_ids")) if _text(value)],
    )
    ranked = []
    for entry in entries:
        if entry.get("status", "candidate") == "retired":
            continue
        score, reasons = _candidate_score(entry, query, binding)
        ranked.append({
            "candidate": entry,
            "score": round(score, 3),
            "reasons": reasons,
            "recommendation_type": "bound" if _text(entry.get("meme_family_id")) in _strings(binding.get("preferred_family_ids")) else "label_adjacent" if any("戏剧效果相近" in reason for reason in reasons) else "context_fit",
        })
    ranked.sort(key=lambda item: (-item["score"], item["candidate"].get("id", "")))
    phonetic = recommend_phonetic_candidates(
        query,
        entries=load_phonetic_entries(),
        limit=limit,
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "binding_context": binding,
        "recommendations": ranked[:max(1, limit)],
        "candidate_pool_count": len(ranked),
        "phonetic_recommendations": phonetic["recommendations"],
        "phonetic_candidate_pool_count": phonetic["candidate_pool_count"],
        "canon_status": "review_required",
    }


def recommend_phonetic_candidates(
    query: dict[str, Any],
    *,
    entries: Optional[list[dict[str, Any]]] = None,
    limit: int = 12,
) -> dict[str, Any]:
    """Recommend person/place/event name puns from structured entity context."""
    entries = entries if entries is not None else load_phonetic_entries()
    context = query.get("meme_context") if isinstance(query.get("meme_context"), dict) else {}
    carrier_types = _strings(context.get("phonetic_carrier_types") or context.get("carrier_types"))
    entity_keys = _strings(query.get("phonetic_entity_keys")) | _strings(query.get("entity_keys"))
    entity_keys |= {f"character:{value}" for value in _strings(query.get("character_names"))}
    entity_keys |= {f"location:{value}" for value in _strings(query.get("setting_names"))}
    entity_keys |= {f"event:{value}" for value in _strings(query.get("event_names"))}
    effects = _strings(context.get("effect_tags") or context.get("dramatic_effects"))
    trigger_ids = _strings(context.get("trigger_ids"))
    ranked = []
    for entry in entries:
        if entry.get("status", "candidate") == "retired":
            continue
        if carrier_types and entry.get("carrier_type") not in carrier_types:
            continue
        if entity_keys and entry.get("entity_key") not in entity_keys:
            continue
        entry_effects = _strings(entry.get("effect_tags"))
        entry_triggers = {
            _text(item.get("id"))
            for item in _list(entry.get("trigger_conditions"))
            if isinstance(item, dict) and _text(item.get("id"))
        }
        score = 0.0
        reasons: list[str] = []
        if entry.get("entity_key") in entity_keys:
            score += 8
            reasons.append("实体绑定")
        if entry.get("carrier_type") in carrier_types:
            score += 3
            reasons.append("载体类型匹配")
        if effects.intersection(entry_effects):
            score += 3
            reasons.append("戏剧效果匹配")
        if trigger_ids.intersection(entry_triggers):
            score += 2
            reasons.append("触发条件匹配")
        if not reasons:
            reasons.append("谐音结构候选")
        ranked.append({"candidate": entry, "score": round(score, 3), "reasons": reasons, "recommendation_type": "phonetic_pun"})
    ranked.sort(key=lambda item: (-item["score"], item["candidate"].get("id", "")))
    return {
        "schema_version": SCHEMA_VERSION,
        "recommendations": ranked[:max(1, limit)],
        "candidate_pool_count": len(ranked),
        "requested_carrier_types": sorted(carrier_types),
        "requested_entity_keys": sorted(entity_keys),
        "canon_status": "review_required",
    }


def similar_phonetic_pool(
    seed_id: str,
    *,
    entries: Optional[list[dict[str, Any]]] = None,
    limit: int = 12,
) -> dict[str, Any]:
    """Return phonetic alternatives sharing entity, carrier or dramatic effect."""
    entries = entries if entries is not None else load_phonetic_entries()
    seed = next((entry for entry in entries if entry.get("id") == seed_id), None)
    if not seed:
        return {"schema_version": SCHEMA_VERSION, "seed_id": seed_id, "similar_candidates": [], "errors": [f"unknown phonetic_pun_id: {seed_id}"]}
    seed_effects = _strings(seed.get("effect_tags"))
    ranked = []
    for entry in entries:
        if entry.get("id") == seed_id or entry.get("status", "candidate") == "retired":
            continue
        score = 0.0
        reasons: list[str] = []
        if entry.get("entity_key") == seed.get("entity_key"):
            score += 6
            reasons.append("同一实体的别名变体")
        if entry.get("carrier_type") == seed.get("carrier_type"):
            score += 2
            reasons.append("同一命名载体")
        overlap = seed_effects.intersection(_strings(entry.get("effect_tags")))
        if overlap:
            score += 2
            reasons.append("效果标签相近")
        if entry.get("relation_type") == seed.get("relation_type"):
            score += 1
            reasons.append("谐音关系相近")
        if score:
            ranked.append({"candidate": entry, "score": round(score, 3), "reasons": reasons, "relation": "phonetic_near_neighbor"})
    ranked.sort(key=lambda item: (-item["score"], item["candidate"].get("id", "")))
    return {"schema_version": SCHEMA_VERSION, "seed_id": seed_id, "similar_candidates": ranked[:max(1, limit)], "candidate_pool_count": len(ranked), "canon_status": "review_required"}


def similar_meme_pool(
    seed_id: str,
    *,
    entries: Optional[list[dict[str, Any]]] = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Return a reviewable near-neighbor pool based on structured fields."""
    entries = entries if entries is not None else load_meme_entries()
    seed = next((entry for entry in entries if entry.get("id") == seed_id), None)
    if not seed:
        return {"schema_version": SCHEMA_VERSION, "seed_id": seed_id, "similar_candidates": [], "errors": [f"unknown meme_id: {seed_id}"]}
    seed_effects = _entry_effects(seed)
    seed_triggers = _trigger_ids(seed)
    seed_subcategories = _strings(seed.get("subcategories"))
    seed_genres = _strings(seed.get("genre_tags"))
    seed_family = _text(seed.get("meme_family_id"))
    ranked = []
    for entry in entries:
        if entry.get("id") == seed_id or entry.get("status", "candidate") == "retired":
            continue
        entry_effects = _entry_effects(entry)
        score = 0.0
        reasons: list[str] = []
        if _text(entry.get("meme_family_id")) == seed_family:
            score += 6
            reasons.append("同一梗族的场景变体")
        if entry.get("category") == seed.get("category"):
            score += 2
            reasons.append("同一语义分类")
        if _entry_primary_effect(entry) == _entry_primary_effect(seed):
            score += 2
            reasons.append("主戏剧效果相同")
        if seed_effects.intersection(entry_effects):
            score += 2 * min(len(seed_effects.intersection(entry_effects)), 2)
            reasons.append("效果标签相近")
        if seed_triggers.intersection(_trigger_ids(entry)):
            score += 2
            reasons.append("触发条件相近")
        if seed_subcategories.intersection(_strings(entry.get("subcategories"))):
            score += 1
            reasons.append("子分类相近")
        if seed_genres.intersection(_strings(entry.get("genre_tags"))):
            score += 0.5
            reasons.append("题材适配相近")
        if score <= 0:
            continue
        relation = "same_family_variant" if _text(entry.get("meme_family_id")) == seed_family else "structured_near_neighbor"
        ranked.append({"candidate": entry, "score": round(score, 3), "relation": relation, "reasons": reasons})
    ranked.sort(key=lambda item: (-item["score"], item["candidate"].get("id", "")))
    return {
        "schema_version": SCHEMA_VERSION,
        "seed_id": seed_id,
        "seed_family_id": seed_family,
        "similar_candidates": ranked[:max(1, limit)],
        "candidate_pool_count": len(ranked),
        "canon_status": "review_required",
    }


def validate_association_registry(data: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    if data.get("policy", {}).get("binding_is_preference_not_canon") is not True:
        errors.append("binding policy must keep bindings out of canon")
    seen: set[str] = set()
    for group in ("character_bindings", "setting_bindings"):
        if not isinstance(data.get(group), list):
            errors.append(f"{group} must be a list")
            continue
        for position, item in enumerate(data[group]):
            key = item.get("entity_key") if isinstance(item, dict) else None
            if not key:
                errors.append(f"{group}[{position}] missing entity_key")
            elif key in seen:
                errors.append(f"duplicate entity_key: {key}")
            else:
                seen.add(key)
            if isinstance(item, dict) and not (_strings(item.get("preferred_family_ids")) or _strings(item.get("preferred_categories")) or _strings(item.get("preferred_effects"))):
                errors.append(f"{group}[{position}] needs a preference")
    return {"status": "pass" if not errors else "error", "binding_count": len(seen), "errors": errors}


def validate_phonetic_bank(data: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return {"status": "error", "entry_count": 0, "errors": ["entries must be a list"]}
    if data.get("policy", {}).get("candidate_only") is not True:
        errors.append("phonetic bank must remain candidate-only")
    ids: set[str] = set()
    required = {"id", "carrier_type", "entity_key", "source_name", "pun_label", "relation_type", "effect_tags", "trigger_conditions", "transforms", "suitable_contexts", "avoid_contexts", "risk_level", "status"}
    for position, entry in enumerate(entries):
        prefix = f"entry[{position}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        missing = sorted(required - set(entry))
        if missing:
            errors.append(f"{prefix} missing {', '.join(missing)}")
        entry_id = entry.get("id")
        if entry_id in ids:
            errors.append(f"duplicate id: {entry_id}")
        ids.add(entry_id)
        if entry.get("carrier_type") not in PHONETIC_TYPES:
            errors.append(f"{prefix} invalid carrier_type")
        for field in ("effect_tags", "trigger_conditions", "transforms", "suitable_contexts", "avoid_contexts"):
            if not isinstance(entry.get(field), list) or not entry.get(field):
                errors.append(f"{prefix} needs non-empty {field}")
    return {"status": "pass" if not errors else "error", "entry_count": len(entries), "unique_id_count": len(ids), "errors": errors}

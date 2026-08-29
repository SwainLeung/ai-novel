#!/usr/bin/env python3
"""Entity naming registry, AI name-generation contract and lifecycle checks."""

from __future__ import annotations

import json
import re
import unicodedata
from copy import deepcopy
from pathlib import Path
from typing import Any, Optional

from project_artifact_paths import creative_artifact_path

NAME_SCHEMA_VERSION = "name-registry-v1"
VALID_ENTITY_TYPES = {"character", "faction", "force", "location", "event"}
VALID_ENTITY_CLASSES = {"protagonist", "supporting_character", "faction", "force", "location", "event"}
VALID_ENTITY_STATUSES = {"candidate", "active", "retired"}
VALID_LAYERS = {"canonical", "codename", "title", "alias", "slang", "phonetic_candidate"}
VALID_NAME_STATUSES = {"candidate", "active", "retired"}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _strings(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        return [_text(item) for item in value if _text(item)]
    return [_text(value)] if _text(value) else []


def normalize_name(value: str) -> str:
    """Normalize spacing/punctuation for deterministic collision checks."""
    text = unicodedata.normalize("NFKC", _text(value)).casefold()
    return re.sub(r"[^0-9a-z\u3400-\u9fff]+", "", text)


def load_name_registry(path: Optional[Path] = None) -> dict[str, Any]:
    path = path or creative_artifact_path("name_registry.json", "name-registry")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": "name-registry-empty", "schema_version": NAME_SCHEMA_VERSION, "entities": [], "audit_log": []}
    return data if isinstance(data, dict) else {"version": "name-registry-empty", "schema_version": NAME_SCHEMA_VERSION, "entities": [], "audit_log": []}


def _find_entity(registry: dict[str, Any], entity_id: str) -> Optional[dict[str, Any]]:
    return next((item for item in registry.get("entities", []) if isinstance(item, dict) and item.get("entity_id") == entity_id), None)


def _active_name_records(registry: dict[str, Any]):
    for entity in registry.get("entities", []):
        if not isinstance(entity, dict):
            continue
        for record in entity.get("names", []):
            if isinstance(record, dict) and record.get("status") == "active":
                yield entity, record


def validate_name_registry(registry: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    entities = registry.get("entities") if isinstance(registry, dict) else None
    if not isinstance(entities, list):
        return {"status": "error", "entity_count": 0, "errors": ["entities must be a list"], "warnings": []}
    seen_entity_ids: set[str] = set()
    seen_name_ids: set[str] = set()
    active_names: dict[str, tuple[str, str]] = {}
    for position, entity in enumerate(entities):
        prefix = f"entity[{position}]"
        if not isinstance(entity, dict):
            errors.append(f"{prefix} must be an object")
            continue
        entity_id = _text(entity.get("entity_id"))
        if not entity_id or entity_id in seen_entity_ids:
            errors.append(f"{prefix} has missing or duplicate entity_id")
        seen_entity_ids.add(entity_id)
        if entity.get("entity_type") not in VALID_ENTITY_TYPES:
            errors.append(f"{prefix} has invalid entity_type")
        if entity.get("entity_class") not in VALID_ENTITY_CLASSES:
            errors.append(f"{prefix} has invalid entity_class")
        if entity.get("status") not in VALID_ENTITY_STATUSES:
            errors.append(f"{prefix} has invalid entity status")
        names = entity.get("names")
        if not isinstance(names, list) or not names:
            errors.append(f"{prefix} needs names")
            continue
        canonical_active = 0
        for name_position, record in enumerate(names):
            record_prefix = f"{prefix}.names[{name_position}]"
            if not isinstance(record, dict):
                errors.append(f"{record_prefix} must be an object")
                continue
            name_id = _text(record.get("name_id"))
            value = _text(record.get("value"))
            if not name_id or name_id in seen_name_ids:
                errors.append(f"{record_prefix} has missing or duplicate name_id")
            seen_name_ids.add(name_id)
            if not value:
                errors.append(f"{record_prefix} has empty value")
            if record.get("layer") not in VALID_LAYERS:
                errors.append(f"{record_prefix} has invalid layer")
            if record.get("status") not in VALID_NAME_STATUSES:
                errors.append(f"{record_prefix} has invalid status")
            if record.get("layer") == "canonical" and record.get("status") == "active":
                canonical_active += 1
            if record.get("status") == "active":
                key = normalize_name(value)
                previous = active_names.get(key)
                if previous and previous[0] != entity_id:
                    errors.append(f"active name collision: {value} ({previous[1]} / {entity.get('entity_key')})")
                active_names[key] = (entity_id, value)
        if entity.get("status") == "active" and canonical_active != 1:
            errors.append(f"{prefix} must have exactly one active canonical name")
        if entity.get("status") == "candidate" and canonical_active > 0:
            errors.append(f"{prefix} candidate entity cannot have an active canonical name")
        if entity.get("status") == "retired" and canonical_active > 0:
            errors.append(f"{prefix} retired entity cannot have an active canonical name")
    policy = registry.get("policy", {})
    if policy.get("candidate_never_enters_canon_automatically") is not True:
        errors.append("policy must keep candidates out of canon")
    if policy.get("retirement_is_soft_delete") is not True:
        errors.append("policy must use soft-delete retirement")
    if not registry.get("audit_log") == [] and not isinstance(registry.get("audit_log"), list):
        errors.append("audit_log must be a list")
    return {"status": "error" if errors else "warning" if warnings else "pass", "entity_count": len(entities), "active_name_count": len(active_names), "errors": errors, "warnings": warnings}


def build_name_generation_contract(
    entity_type: str,
    entity_class: str,
    *,
    count: int = 12,
    style_constraints: Optional[list[str]] = None,
    required_layers: Optional[list[str]] = None,
    forbidden_names: Optional[list[str]] = None,
    setting_context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build an AI-ready structured name request; creative naming remains AI-led."""
    if entity_type not in VALID_ENTITY_TYPES:
        raise ValueError(f"unsupported entity_type: {entity_type}")
    if entity_class not in VALID_ENTITY_CLASSES:
        raise ValueError(f"unsupported entity_class: {entity_class}")
    count = max(1, min(int(count), 50))
    layers = [layer for layer in (required_layers or ["canonical", "alias", "phonetic_candidate"]) if layer in VALID_LAYERS]
    return {
        "schema_version": "name-generation-v1",
        "entity_type": entity_type,
        "entity_class": entity_class,
        "count": count,
        "style_constraints": _strings(style_constraints),
        "required_layers": layers,
        "forbidden_names": _strings(forbidden_names),
        "setting_context": setting_context or {},
        "output_schema": {
            "value": "string",
            "layer": "canonical|codename|title|alias|slang|phonetic_candidate",
            "pronunciation_note": "string",
            "semantic_intent": "string",
            "risk_level": "low|medium|high",
        },
        "instruction": "生成候选名而非直接改写 canon；说明读音关系、语义意图、时代/阵营适配和潜在歧义，并避免与已有名称冲突。",
        "review_required": True,
    }


def accept_name_candidates(
    candidates: list[dict[str, Any]],
    *,
    registry: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Normalize AI-produced candidates without registering them as canon."""
    registry = registry or load_name_registry()
    existing = {
        normalize_name(record.get("value", ""))
        for entity in registry.get("entities", [])
        if isinstance(entity, dict)
        for record in entity.get("names", [])
        if isinstance(record, dict) and record.get("status") != "retired"
    }
    accepted: list[dict[str, Any]] = []
    errors: list[str] = []
    for position, candidate in enumerate(candidates if isinstance(candidates, list) else []):
        if not isinstance(candidate, dict):
            errors.append(f"candidate[{position}] must be an object")
            continue
        value = _text(candidate.get("value"))
        layer = candidate.get("layer")
        normalized = normalize_name(value)
        if not value or not normalized:
            errors.append(f"candidate[{position}] has empty value")
            continue
        if layer not in VALID_LAYERS:
            errors.append(f"candidate[{position}] has invalid layer")
            continue
        if normalized in existing:
            errors.append(f"candidate[{position}] collides with active name: {value}")
            continue
        existing.add(normalized)
        accepted.append({
            "candidate_id": _text(candidate.get("candidate_id")) or f"name_candidate_{position + 1:03d}",
            "value": value,
            "layer": layer,
            "pronunciation_note": _text(candidate.get("pronunciation_note")),
            "semantic_intent": _text(candidate.get("semantic_intent")),
            "risk_level": _text(candidate.get("risk_level")) or "medium",
            "status": "candidate",
            "review_required": True,
        })
    return {"schema_version": "name-generation-v1", "accepted": accepted, "errors": errors, "canon_status": "review_required"}


def register_name(
    registry: dict[str, Any],
    entity_id: str,
    value: str,
    layer: str,
    *,
    status: str = "candidate",
    visibility: str = "public",
    source: str = "ai_name_generation",
    registered_at: str = "2026-08-28",
    reason: str = "",
) -> dict[str, Any]:
    """Register a name or candidate with collision and canonical guards."""
    result = deepcopy(registry)
    entity = _find_entity(result, entity_id)
    value = _text(value)
    if not entity:
        raise ValueError(f"unknown entity_id: {entity_id}")
    if not value or layer not in VALID_LAYERS or status not in VALID_NAME_STATUSES:
        raise ValueError("invalid name value, layer or status")
    normalized = normalize_name(value)
    for other_entity in result.get("entities", []):
        for record in other_entity.get("names", []):
            if record.get("status") != "retired" and normalize_name(record.get("value", "")) == normalized and other_entity.get("entity_id") != entity_id:
                raise ValueError(f"name collision: {value}")
    if layer == "canonical" and status == "active":
        active_canonical = [record for record in entity.get("names", []) if record.get("layer") == "canonical" and record.get("status") == "active"]
        if active_canonical:
            raise ValueError("entity already has an active canonical name; retire or replace it first")
    name_id = f"name_{entity_id}_{len(entity.get('names', [])) + 1:03d}"
    record = {"name_id": name_id, "value": value, "layer": layer, "status": status, "visibility": visibility, "source": source, "registered_at": registered_at}
    entity.setdefault("names", []).append(record)
    result.setdefault("audit_log", []).append({"operation": "register", "name_id": name_id, "entity_id": entity_id, "value": value, "date": registered_at, "reason": reason, "status": status})
    return {"registry": result, "record": record, "status": "registered"}


def register_entity(
    registry: dict[str, Any],
    entity_id: str,
    entity_key: str,
    entity_type: str,
    entity_class: str,
    canonical_name: str,
    *,
    status: str = "candidate",
    source: str = "ai_name_generation",
    registered_at: str = "2026-08-28",
) -> dict[str, Any]:
    """Register a new character/faction/force/location/event with one name."""
    result = deepcopy(registry)
    if entity_type not in VALID_ENTITY_TYPES or entity_class not in VALID_ENTITY_CLASSES:
        raise ValueError("invalid entity_type or entity_class")
    if any(item.get("entity_id") == entity_id or item.get("entity_key") == entity_key for item in result.get("entities", []) if isinstance(item, dict)):
        raise ValueError("entity_id or entity_key already registered")
    if not _text(canonical_name):
        raise ValueError("canonical_name cannot be empty")
    entity = {
        "entity_id": entity_id,
        "entity_key": entity_key,
        "entity_type": entity_type,
        "entity_class": entity_class,
        "source": source,
        "status": "active" if status == "active" else "candidate",
        "names": [],
    }
    result.setdefault("entities", []).append(entity)
    registered = register_name(result, entity_id, canonical_name, "canonical", status=status, source=source, registered_at=registered_at, reason="entity registration")
    result = registered["registry"]
    result.setdefault("audit_log", []).append({"operation": "register_entity", "entity_id": entity_id, "entity_key": entity_key, "date": registered_at, "status": status})
    return {"registry": result, "entity": _find_entity(result, entity_id), "status": "registered"}


def retire_name(
    registry: dict[str, Any],
    name_id: str,
    *,
    reason: str,
    replacement_name_id: Optional[str] = None,
    retired_at: str = "2026-08-28",
) -> dict[str, Any]:
    """Soft-delete a name and keep its historical record and replacement link."""
    result = deepcopy(registry)
    found_entity = None
    found_record = None
    for entity in result.get("entities", []):
        for record in entity.get("names", []):
            if record.get("name_id") == name_id:
                found_entity, found_record = entity, record
                break
        if found_record:
            break
    if not found_record:
        raise ValueError(f"unknown name_id: {name_id}")
    if found_record.get("status") == "retired":
        raise ValueError(f"name already retired: {name_id}")
    if found_record.get("layer") == "canonical" and not replacement_name_id:
        raise ValueError("retiring a canonical name requires replacement_name_id")
    if replacement_name_id:
        replacement = next((record for record in found_entity.get("names", []) if record.get("name_id") == replacement_name_id), None)
        if not replacement or replacement.get("status") not in {"active", "candidate"} or replacement.get("layer") != "canonical":
            raise ValueError("replacement_name_id must belong to the same entity and remain available")
    found_record["status"] = "retired"
    found_record["retired_at"] = retired_at
    found_record["retirement_reason"] = reason
    if replacement_name_id:
        found_record["replacement_name_id"] = replacement_name_id
        replacement = next(record for record in found_entity.get("names", []) if record.get("name_id") == replacement_name_id)
        replacement["status"] = "active"
        replacement["activated_at"] = retired_at
    result.setdefault("audit_log", []).append({"operation": "retire", "name_id": name_id, "entity_id": found_entity.get("entity_id"), "date": retired_at, "reason": reason, "replacement_name_id": replacement_name_id})
    return {"registry": result, "record": found_record, "status": "retired"}


def retire_entity(
    registry: dict[str, Any],
    entity_id: str,
    *,
    reason: str,
    retired_at: str = "2026-08-28",
) -> dict[str, Any]:
    """Retire an entity and all active names while preserving historical references."""
    result = deepcopy(registry)
    entity = _find_entity(result, entity_id)
    if not entity:
        raise ValueError(f"unknown entity_id: {entity_id}")
    if entity.get("status") == "retired":
        raise ValueError(f"entity already retired: {entity_id}")
    entity["status"] = "retired"
    for record in entity.get("names", []):
        if record.get("status") == "active":
            record["status"] = "retired"
            record["retired_at"] = retired_at
            record["retirement_reason"] = reason
    result.setdefault("audit_log", []).append({"operation": "retire_entity", "entity_id": entity_id, "date": retired_at, "reason": reason})
    return {"registry": result, "entity": entity, "status": "retired"}


def build_name_context(entity_ids: list[str], registry: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Expose canonical/active aliases while keeping candidates in a separate lane."""
    registry = registry or load_name_registry()
    requested = set(_strings(entity_ids))
    entities = []
    for entity in registry.get("entities", []):
        if not isinstance(entity, dict) or entity.get("entity_id") not in requested:
            continue
        active = [record for record in entity.get("names", []) if record.get("status") == "active"]
        candidates = [record for record in entity.get("names", []) if record.get("status") == "candidate"]
        entities.append({
            "entity_id": entity.get("entity_id"),
            "entity_key": entity.get("entity_key"),
            "entity_type": entity.get("entity_type"),
            "entity_class": entity.get("entity_class"),
            "canonical": next((record for record in active if record.get("layer") == "canonical"), None),
            "active_aliases": [record for record in active if record.get("layer") != "canonical"],
            "candidate_names": candidates,
            "rule": "正式名、代号、俗称和谐音候选分层；候选必须审核后才能替换或新增 canon。",
        })
    return {"schema_version": NAME_SCHEMA_VERSION, "entities": entities, "canon_status": "review_required"}

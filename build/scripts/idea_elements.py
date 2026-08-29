"""Import-clue and composable-idea contracts.

The contract deliberately separates source evidence from abstractions. Both
remain review candidates until an explicit human/AI decision promotes them to
planning input or canon.
"""

from __future__ import annotations

import hashlib
import random
from typing import Any


SCHEMA_VERSION = "idea-elements-v1"
CLUE_KINDS = {"text", "outline", "event", "character", "setting", "constraint", "unknown"}
ELEMENT_KINDS = {
    "conflict_mechanism",
    "character_desire",
    "relationship_tension",
    "scene_image",
    "information_gap",
    "turn_method",
    "hook_shape",
    "rhythm_function",
    "ending_direction",
    "world_rule",
    "power_progression",
    "system_mechanism",
}
DECISIONS = {"candidate", "accepted", "edited", "rejected", "isolated"}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _id(prefix: str, value: str) -> str:
    return f"{prefix}_{hashlib.sha1(value.encode('utf-8')).hexdigest()[:12]}"


def build_clue(
    source_id: str,
    source_kind: str,
    locator: str,
    raw_text: str,
    *,
    normalized_claim: str = "",
    confidence: float = 0.0,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    raw_text = _text(raw_text)
    if not raw_text:
        raise ValueError("clue raw_text 不能为空")
    clue_id = _id("clue", f"{source_id}:{locator}:{raw_text}")
    return {
        "clue_id": clue_id,
        "source_id": _text(source_id) or "unknown-source",
        "source_kind": _text(source_kind) if source_kind in CLUE_KINDS else "unknown",
        "locator": _text(locator) or "unknown",
        "raw_text": raw_text,
        "normalized_claim": _text(normalized_claim),
        "confidence": max(0.0, min(float(confidence), 1.0)),
        "tags": [str(item) for item in (tags or []) if _text(item)],
        "review_status": "candidate",
        "canon_status": "not_canon",
    }


def build_idea_element(
    element_kind: str,
    abstraction: str,
    source_clue_ids: list[str],
    *,
    applicability: list[str] | None = None,
    forbidden_conditions: list[str] | None = None,
    canon_conflicts: list[str] | None = None,
    confidence: float = 0.0,
    compatibility: list[str] | None = None,
) -> dict[str, Any]:
    if element_kind not in ELEMENT_KINDS:
        raise ValueError(f"未知思路要素类型：{element_kind}")
    abstraction = _text(abstraction)
    if not abstraction:
        raise ValueError("思路要素 abstraction 不能为空")
    element_id = _id("idea", f"{element_kind}:{abstraction}:{','.join(source_clue_ids)}")
    return {
        "element_id": element_id,
        "element_kind": element_kind,
        "abstraction": abstraction,
        "source_clue_ids": sorted({_text(item) for item in source_clue_ids if _text(item)}),
        "applicability": [str(item) for item in (applicability or []) if _text(item)],
        "forbidden_conditions": [str(item) for item in (forbidden_conditions or []) if _text(item)],
        "canon_conflicts": [str(item) for item in (canon_conflicts or []) if _text(item)],
        "compatibility": [str(item) for item in (compatibility or []) if _text(item)],
        "confidence": max(0.0, min(float(confidence), 1.0)),
        "review_status": "candidate",
        "canon_status": "not_canon",
        "usage_count": 0,
    }


def normalize_import_bundle(payload: dict[str, Any], *, source_id: str = "import") -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("导入内容必须是 JSON 对象")
    clues: list[dict[str, Any]] = []
    for raw in payload.get("clues", []):
        if not isinstance(raw, dict):
            continue
        clue = build_clue(
            raw.get("source_id") or source_id,
            raw.get("source_kind", "unknown"),
            raw.get("locator", "unknown"),
            raw.get("raw_text") or raw.get("text", ""),
            normalized_claim=raw.get("normalized_claim", ""),
            confidence=raw.get("confidence", 0.0),
            tags=raw.get("tags", []),
        )
        clue["review_status"] = raw.get("review_status", "candidate") if raw.get("review_status") in DECISIONS else "candidate"
        clues.append(clue)
    clue_ids = {item["clue_id"] for item in clues}
    elements: list[dict[str, Any]] = []
    for raw in payload.get("elements", []):
        if not isinstance(raw, dict):
            continue
        source_clue_ids = [item for item in raw.get("source_clue_ids", []) if item in clue_ids]
        if not source_clue_ids:
            continue
        element = build_idea_element(
            raw.get("element_kind", "conflict_mechanism"),
            raw.get("abstraction", ""),
            source_clue_ids,
            applicability=raw.get("applicability", []),
            forbidden_conditions=raw.get("forbidden_conditions", []),
            canon_conflicts=raw.get("canon_conflicts", []),
            confidence=raw.get("confidence", 0.0),
            compatibility=raw.get("compatibility", []),
        )
        element["review_status"] = raw.get("review_status", "candidate") if raw.get("review_status") in DECISIONS else "candidate"
        elements.append(element)
    bundle = {
        "schema_version": SCHEMA_VERSION,
        "bundle_id": _id("bundle", source_id),
        "source": payload.get("source", {"source_id": source_id}),
        "clues": clues,
        "idea_elements": elements,
        "compositions": [],
        "canon_status": "not_canon",
        "review_required": True,
        "do_not_write_source_text_to正文": True,
    }
    validation = validate_import_bundle(bundle)
    bundle["validation"] = validation
    return bundle


def validate_import_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    clues = bundle.get("clues") if isinstance(bundle, dict) else None
    elements = bundle.get("idea_elements") if isinstance(bundle, dict) else None
    if bundle.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version 不匹配")
    if not isinstance(clues, list):
        errors.append("clues 必须是数组")
        clues = []
    if not isinstance(elements, list):
        errors.append("idea_elements 必须是数组")
        elements = []
    clue_ids = set()
    for clue in clues:
        clue_id = clue.get("clue_id") if isinstance(clue, dict) else None
        if not clue_id or clue_id in clue_ids:
            errors.append(f"clue_id 无效或重复：{clue_id}")
        clue_ids.add(clue_id)
        if isinstance(clue, dict) and clue.get("canon_status") != "not_canon":
            errors.append(f"clue {clue_id} 不得直接进入 canon")
    element_ids = set()
    for element in elements:
        element_id = element.get("element_id") if isinstance(element, dict) else None
        if not element_id or element_id in element_ids:
            errors.append(f"element_id 无效或重复：{element_id}")
        element_ids.add(element_id)
        if isinstance(element, dict):
            if element.get("element_kind") not in ELEMENT_KINDS:
                errors.append(f"element {element_id} 类型无效")
            if not set(element.get("source_clue_ids", [])).issubset(clue_ids):
                errors.append(f"element {element_id} 引用了不存在的 clue")
            if element.get("canon_status") != "not_canon":
                errors.append(f"element {element_id} 不得直接进入 canon")
    return {
        "status": "pass" if not errors else "error",
        "clue_count": len(clues),
        "element_count": len(elements),
        "errors": errors,
    }


def compose_idea_elements(elements: list[dict[str, Any]], *, seed: int | None = None, count: int = 2) -> dict[str, Any]:
    candidates = [item for item in elements if isinstance(item, dict) and item.get("review_status") in {"candidate", "accepted", "edited"}]
    if len(candidates) < count:
        return {"status": "insufficient", "selected": [], "canon_status": "not_canon", "reversible": True}
    rng = random.Random(seed)
    selected = rng.sample(candidates, count)
    conflicts = sorted({conflict for item in selected for conflict in item.get("canon_conflicts", [])})
    composition = {
        "composition_id": _id("composition", ":".join(item["element_id"] for item in selected)),
        "seed": seed,
        "selected_element_ids": [item["element_id"] for item in selected],
        "source_clue_ids": sorted({clue for item in selected for clue in item.get("source_clue_ids", [])}),
        "composition_reason": "受控随机组合候选要素；结果需重新通过规划、连续性和查重门禁",
        "conflicts": conflicts,
        "status": "candidate",
        "canon_status": "not_canon",
        "reversible": True,
    }
    return composition


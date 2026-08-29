#!/usr/bin/env python3
"""章节粗纲的 novel 实体论契约。

粗纲不是实体数据库的替代品，而是“本章发生了什么状态变化”的可编译断言：
时间、地点、实体、关系、事件影响和信息可见性都必须能回溯到稳定实体 ID。
旧版粗纲可以被安全归一化，但会显式标记为 legacy_inferred，避免把推断
冒充成作者已经确认的 canon。
"""

from __future__ import annotations

import hashlib
import re
from copy import deepcopy
from typing import Any, Dict, Iterable, List, Optional

from meme_continuity import build_meme_continuity_context
from name_registry import build_name_context


ENTITY_SCHEMA_VERSION = "v1.2.0"
ENTITY_REF_GROUPS = ("characters", "factions", "locations", "objects", "events", "threads", "abilities")
MODEL_KINDS = {
    "character": "characters",
    "faction": "factions",
    "location": "locations",
    "object": "objects",
    "event": "events",
    "plot_thread": "threads",
    "ability": "abilities",
}


def stable_entity_id(kind: str, name: str) -> str:
    """与 world_model_adapter 保持同一套稳定 ID 算法。"""
    digest = hashlib.sha1(f"{kind}:{name}".encode("utf-8")).hexdigest()[:12]
    return f"{kind}_{digest}"


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _model_items(model: Optional[Dict[str, Any]]) -> Iterable[Dict[str, Any]]:
    if not isinstance(model, dict):
        return []
    return [
        item
        for collection in ("entities", "systems")
        for item in model.get(collection, [])
        if isinstance(item, dict) and item.get("id")
    ]


def _find_model_entity(name: str, kind: str, model: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    name = _text(name)
    if not name:
        return None
    candidates = []
    for item in _model_items(model):
        if item.get("kind") != kind:
            continue
        terms = [_text(item.get("name")), *[_text(alias) for alias in _as_list(item.get("aliases"))]]
        if name in terms or any(name in term or term in name for term in terms if term):
            candidates.append(item)
    return candidates[0] if candidates else None


def _entity_ref(kind: str, name: str, model: Optional[Dict[str, Any]] = None) -> str:
    found = _find_model_entity(name, kind, model)
    return _text(found.get("id")) if found else stable_entity_id(kind, name)


def _texture_anchor(anchor_kind: str, statement: str, source: str,
                    allowed_variation: str, forbidden_break: str,
                    callbacks: Optional[List[str]] = None) -> Dict[str, Any]:
    digest = hashlib.sha1(f"{anchor_kind}:{statement}".encode("utf-8")).hexdigest()[:10]
    return {
        "anchor_id": f"texture_{digest}",
        "kind": anchor_kind,
        "statement": statement,
        "allowed_variation": allowed_variation,
        "forbidden_break": forbidden_break,
        "callback_signals": callbacks or [],
        "source": source,
    }


def build_invariant_texture(row: Dict[str, Any], model: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """从角色 canon 提取“变化中的不变”，供章节级写作执行。"""
    refs = build_entity_refs(row, model)
    lookup = {item.get("id"): item for item in _model_items(model)}
    textures: List[Dict[str, Any]] = []
    for entity_id in refs.get("characters", []):
        item = lookup.get(entity_id, {})
        attributes = item.get("attributes", {}) if isinstance(item, dict) else {}
        name = _text(item.get("name")) or entity_id
        source = _text(item.get("source")) or "build/dict/characters.json"
        anchors: List[Dict[str, Any]] = []
        for value in _as_list(attributes.get("personality"))[:3]:
            if _text(value):
                anchors.append(_texture_anchor(
                    "temperament",
                    _text(value),
                    source,
                    "可通过不同情境、语气和具体行动表现，不要求重复原句。",
                    "不得无因反转为相反性格或只用旁白标签宣布。",
                ))
        for value in _as_list(attributes.get("creed"))[:2]:
            if _text(value):
                anchors.append(_texture_anchor(
                    "thinking_heuristic",
                    _text(value),
                    source,
                    "允许在压力下出现犹豫、误判或局部让步，但选择仍应留下这条思维捷径的痕迹。",
                    "不得在没有代价和解释时直接采用与信条相反的决策。",
                ))
        if _text(attributes.get("memory_point")):
            anchors.append(_texture_anchor(
                "behavioral_signature",
                _text(attributes.get("memory_point")),
                source,
                "可转译为动作、物件、口头习惯、交易方式或关系仪式。",
                "不得只在人物介绍中出现，正文中必须偶尔成为行动证据。",
                [_text(attributes.get("memory_point"))],
            ))
        relationship = _text(attributes.get("relationship"))
        if relationship:
            anchors.append(_texture_anchor(
                "relationship_pattern",
                relationship,
                source,
                "关系可以升级、破裂或重新定义，但旧相处方式应留下残影。",
                "不得把长期关系写成无历史的临时关系。",
            ))
        for value in _as_list(attributes.get("red_lines"))[:3]:
            if _text(value):
                anchors.append(_texture_anchor(
                    "ethical_boundary",
                    _text(value),
                    source,
                    "可以被逼近、测试或付出代价，但突破必须成为重大事件而非随手一句。",
                    "不得为制造爽点而无代价越过。",
                ))
        if not anchors:
            anchors.append(_texture_anchor(
                "continuity_fallback",
                f"{name}的行为应保持前后可辨识",
                source,
                "可由本章场景自然体现。",
                "不得只剩功能性对白。",
            ))
        textures.append({
            "entity_id": entity_id,
            "entity_kind": item.get("kind", "character"),
            "name": name,
            "anchors": anchors,
            "surface_rule": "本章至少让一个锚点通过微动作、措辞、感官细节、关系仪式或选择显形。",
            "continuity_rule": "状态可以变化，锚点的核心倾向不能无因消失。",
            "source": source,
        })
    return textures


def build_texture_obligations(row: Dict[str, Any], textures: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """把稳定锚点变成当前章节可执行的最小任务。"""
    variation = row.get("variation_contract", {}) if isinstance(row.get("variation_contract"), dict) else {}
    selected = variation.get("selected", {}) if isinstance(variation.get("selected"), dict) else {}
    reaction = selected.get("human_reaction", {})
    reaction_id = _text(reaction.get("id")) if isinstance(reaction, dict) else ""
    obligations = []
    for texture in textures:
        anchors = texture.get("anchors", [])
        if not anchors:
            continue
        obligations.append({
            "entity_id": texture.get("entity_id"),
            "anchor_ids": [anchors[0].get("anchor_id")],
            "preferred_surface_mode": reaction_id or "natural_micro_reaction",
            "required_evidence": [
                "至少一个可见微动作/措辞/感官细节/关系仪式",
                "不能用“他很谨慎/她很冷静”等总结句代替",
            ],
        })
    return obligations


def apply_state_continuity_contract(row: Dict[str, Any],
                                    state_registry: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """把本章实体变化接到上一章的实际粗纲状态，而不是每章重新归零。"""
    chapter = int(row.get("chapter", 0) or 0)
    snapshot: Dict[str, Any] = {
        "previous_chapter": max(chapter - 1, 0),
        "state_before": {},
        "carried_entity_ids": [],
        "source": "chapter_outline_state_registry",
    }
    for change in row.get("entity_changes", []):
        if not isinstance(change, dict) or not change.get("entity_id"):
            continue
        entity_id = str(change["entity_id"])
        before = deepcopy(state_registry.get(entity_id, {
            "first_seen_chapter": max(chapter - 1, 0),
            "last_chapter": max(chapter - 1, 0),
            "status": "initial_or_legacy_unknown",
            "last_choice": "",
            "last_causal_result": "",
            "last_hook": "",
        }))
        after = deepcopy(before)
        after.update({
            "last_chapter": chapter,
            "last_choice": _text(row.get("character_choice")),
            "last_causal_result": _text(row.get("causal_result")),
            "last_hook": _text(row.get("hook")),
            "current_decision": _text(row.get("character_choice")),
            "current_pressure": _text(row.get("hook")),
        })
        change["state_before"] = before
        change["state_after"] = after
        change["growth_delta"] = (
            f"承接 ch{max(chapter - 1, 0):03d} 的“{before.get('last_choice', '')}”，"
            f"本章改为“{after.get('current_decision', '')}”，"
            f"并留下“{after.get('current_pressure', '')}”的后续压力。"
        )
        change["knowledge_before"] = [value for value in [before.get("last_causal_result")] if value]
        change["knowledge_after"] = [value for value in [after.get("last_causal_result")] if value]
        state_registry[entity_id] = after
        snapshot["state_before"][entity_id] = before
        snapshot["carried_entity_ids"].append(entity_id)
    row["continuity_snapshot"] = snapshot
    row["state_registry_write"] = {
        entity_id: state_registry[entity_id]
        for entity_id in snapshot["carried_entity_ids"]
    }
    return row


def _names_from_row(row: Dict[str, Any], model: Optional[Dict[str, Any]]) -> Dict[str, List[str]]:
    text = " ".join(_text(row.get(key)) for key in ("title", "type", "core", "hook", "causal_result", "main_conflict"))
    names: Dict[str, List[str]] = {group: [] for group in ENTITY_REF_GROUPS}

    for name in _as_list(row.get("required_characters")):
        if _text(name):
            names["characters"].append(_text(name))
    for item in _as_list(row.get("thread_obligations")):
        if isinstance(item, dict) and _text(item.get("thread_name")):
            names["threads"].append(_text(item["thread_name"]))
    for item in _model_items(model):
        kind = _text(item.get("kind"))
        group = MODEL_KINDS.get(kind)
        if not group:
            continue
        terms = [_text(item.get("name")), *[_text(alias) for alias in _as_list(item.get("aliases"))]]
        if any(term and term in text for term in terms):
            names[group].append(_text(item.get("name")))

    location = _text(row.get("location"))
    if location:
        names["locations"].append(location)
    existing_refs = row.get("entity_refs") if isinstance(row.get("entity_refs"), dict) else {}
    for item in _as_list(existing_refs.get("locations", [])):
        if isinstance(item, dict) and item.get("name"):
            names["locations"].append(_text(item["name"]))

    # 当前主角是全书的默认行动主体；只有项目已有角色模型时才使用模型中的 ID。
    protagonist = _find_model_entity("季爽", "character", model)
    if protagonist:
        names["characters"].insert(0, _text(protagonist.get("name")))
    elif not names["characters"]:
        names["characters"].append("季爽")

    return {key: list(dict.fromkeys(value)) for key, value in names.items()}


def build_entity_refs(row: Dict[str, Any], model: Optional[Dict[str, Any]] = None) -> Dict[str, List[str]]:
    """生成稳定 ID 引用；保留显式 ID，同时兼容旧版自然语言字段。"""
    names = _names_from_row(row, model)
    existing = row.get("entity_refs") if isinstance(row.get("entity_refs"), dict) else {}
    refs: Dict[str, List[str]] = {}
    kind_by_group = {
        "characters": "character",
        "factions": "faction",
        "locations": "location",
        "objects": "object",
        "events": "event",
        "threads": "plot_thread",
        "abilities": "ability",
    }
    for group in ENTITY_REF_GROUPS:
        values: List[str] = []
        for item in _as_list(existing.get(group)):
            if isinstance(item, dict):
                value = _text(item.get("id")) or _entity_ref(item.get("kind", group[:-1]), item.get("name", ""), model)
            else:
                value = _text(item)
            if value:
                values.append(value)
        values.extend(_entity_ref(kind_by_group[group], name, model) for name in names[group])
        refs[group] = list(dict.fromkeys(values))
    return refs


def _protagonist_ref(refs: Dict[str, List[str]]) -> str:
    return (refs.get("characters") or [stable_entity_id("character", "季爽")])[0]


def _thread_ref(item: Dict[str, Any]) -> str:
    return stable_entity_id("plot_thread", _text(item.get("thread_name"))) if _text(item.get("thread_name")) else _text(item.get("thread_id"))


def build_legacy_entity_contract(row: Dict[str, Any], model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """从旧字段推导最小实体状态变化，并明确标注推断来源。"""
    chapter = int(row.get("chapter", 0) or 0)
    refs = build_entity_refs(row, model)
    protagonist = _protagonist_ref(refs)
    location_id = (refs.get("locations") or [""])[0]
    choice = _text(row.get("character_choice")) or "完成本章核心选择"
    causal = _text(row.get("causal_result")) or _text(row.get("hook"))
    hook = _text(row.get("hook"))
    obligations = [item for item in _as_list(row.get("thread_obligations")) if isinstance(item, dict)]
    boundaries = [item for item in _as_list(row.get("future_reveal_boundaries")) if isinstance(item, dict)]
    event_id = stable_entity_id("event", f"chapter_{chapter:04d}")

    entity_changes = [{
        "entity_id": protagonist,
        "kind": "character",
        "state_before": {"chapter_position": max(chapter - 1, 0), "decision": "未完成本章选择"},
        "state_after": {"chapter_position": chapter, "decision": choice, "causal_result": causal},
        "growth_delta": f"通过“{choice}”承担代价，并把局面推进到“{hook or causal}”。",
        "knowledge_before": [],
        "knowledge_after": [causal] if causal else [],
        "inference_source": "legacy_fields",
    }]
    if location_id:
        entity_changes.append({
            "entity_id": location_id,
            "kind": "location",
            "state_before": {"chapter_position": max(chapter - 1, 0), "condition": "承接上一章地点状态"},
            "state_after": {"chapter_position": chapter, "condition": hook or causal},
            "growth_delta": "地点因本章事件留下新的限制或证据。",
            "knowledge_before": [],
            "knowledge_after": [hook] if hook else [],
            "inference_source": "legacy_fields",
        })

    relation_changes = []
    if obligations:
        thread = obligations[0]
        relation_changes.append({
            "source_entity": protagonist,
            "target_entity": _thread_ref(thread),
            "relation_before": "未公开追查",
            "relation_after": "已被本章选择触碰",
            "cause": choice,
            "inference_source": "thread_obligation",
        })

    event_impacts = [{
        "entity_id": protagonist,
        "impact": causal,
        "cost": "信息、风险或关系代价待正文验证",
        "future_obligation": hook,
        "inference_source": "causal_result",
    }, {
        "entity_id": event_id,
        "impact": causal,
        "cost": "本章事件必须在正文中留下可见证据",
        "future_obligation": hook,
        "inference_source": "causal_result",
    }]
    visibility = [{
        "entity_id": _thread_ref(item),
        "visible_to": [protagonist],
        "hidden_from": ["reader", "未涉入角色"],
        "reveal_boundary": next(
            (int(item.get("revelation_chapter")) for item in boundaries if item.get("revelation_chapter") is not None),
            None,
        ),
        "inference_source": "future_reveal_boundaries",
    } for item in boundaries]

    textures = build_invariant_texture(row, model)
    return {
        "schema_version": ENTITY_SCHEMA_VERSION,
        "state_delta": "legacy_inferred",
        "temporal_anchor": {
            "sequence": chapter,
            "story_time": f"第{chapter}章时段",
            "duration": "本章内",
            "before_event": f"ch{chapter - 1:03d}" if chapter > 1 else "故事开端",
            "after_event": f"ch{chapter:03d}",
        },
        "location_state": {
            "location_id": location_id,
            "before": "承接上一章地点状态",
            "after": hook or causal,
            "visibility": "active",
            "inference_source": "legacy_location",
        },
        "entity_changes": entity_changes,
        "relation_changes": relation_changes,
        "event_impacts": event_impacts,
        "entity_visibility": visibility,
        "entity_refs": refs,
        "invariant_texture": textures,
        "texture_obligations": build_texture_obligations(row, textures),
    }


def build_explicit_entity_contract(row: Dict[str, Any], model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """为新生成粗纲建立显式实体网络；字段来自本章语义骨架而非正文猜测。"""
    contract = build_legacy_entity_contract(row, model)
    contract["state_delta"] = "explicit"
    for collection in ("entity_changes", "relation_changes", "event_impacts", "entity_visibility"):
        for item in contract.get(collection, []):
            item["inference_source"] = "outline_semantics"
    contract["location_state"]["inference_source"] = "outline_location"
    textures = build_invariant_texture(row, model)
    contract["invariant_texture"] = textures
    contract["texture_obligations"] = build_texture_obligations(row, textures)
    contract["entity_contract_source"] = {
        "outline": _text(row.get("source")) or "generated_outline",
        "world_model": "build/world_model/world_model.json 或由旧数据源归一化",
        "foreshadowing": "build/pages/plot-threads.json",
        "timeline": "build/canon/events/timeline.json（存在时）",
    }
    return contract


def ensure_entity_contract(row: Dict[str, Any], model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """把一行粗纲补齐到统一实体论 schema；显式字段优先。"""
    result = deepcopy(row)
    legacy = build_legacy_entity_contract(result, model)
    for key, value in legacy.items():
        if result.get(key) in (None, "", [], {}):
            result[key] = value
    result["entity_refs"] = build_entity_refs(result, model)
    result["schema_version"] = _text(result.get("schema_version")) or ENTITY_SCHEMA_VERSION
    result["state_delta"] = _text(result.get("state_delta")) or "explicit"
    result["entity_contract_source"] = {
        "outline": _text(result.get("source")) or "inline_chapter_plan",
        "world_model": "build/world_model/world_model.json 或由旧数据源归一化",
        "foreshadowing": "build/pages/plot-threads.json",
        "timeline": "build/canon/events/timeline.json（存在时）",
    }
    return result


def _same_state(before: Any, after: Any) -> bool:
    return before == after and before not in (None, "", [], {})


def _contains_causal(row: Dict[str, Any], impact: Dict[str, Any]) -> bool:
    causal = _text(row.get("causal_result"))
    text = " ".join(_text(impact.get(key)) for key in ("impact", "cost", "future_obligation"))
    if not causal:
        return bool(text)
    terms = [term for term in re.findall(r"[\u4e00-\u9fff]{2,}", causal) if len(term) >= 2]
    return causal in text or any(term in text for term in terms[:3])


def validate_entity_contract(row: Dict[str, Any], model: Optional[Dict[str, Any]] = None,
                             explicit: bool = False) -> Dict[str, List[Dict[str, Any]]]:
    """返回 errors/warnings，不替调用方决定是否阻断。"""
    raw_has_texture = bool(row.get("invariant_texture")) if isinstance(row, dict) else False
    raw_has_texture_obligations = bool(row.get("texture_obligations")) if isinstance(row, dict) else False
    raw_has_continuity = bool(row.get("continuity_snapshot")) if isinstance(row, dict) else False
    row = ensure_entity_contract(row, model)
    chapter = int(row.get("chapter", 0) or 0)
    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    changes = [item for item in _as_list(row.get("entity_changes")) if isinstance(item, dict)]
    impacts = [item for item in _as_list(row.get("event_impacts")) if isinstance(item, dict)]
    relations = [item for item in _as_list(row.get("relation_changes")) if isinstance(item, dict)]
    boundaries = [item for item in _as_list(row.get("future_reveal_boundaries")) if isinstance(item, dict)]
    visibility = [item for item in _as_list(row.get("entity_visibility")) if isinstance(item, dict)]
    inferred = row.get("state_delta") == "legacy_inferred"

    def issue(target: List[Dict[str, Any]], category: str, message: str) -> None:
        target.append({"category": category, "chapter": chapter, "message": message})

    if not changes and row.get("state_delta") != "none":
        issue(errors if explicit else warnings, "missing_entity_changes", "本章没有实体状态变化；若为纯调查/铺垫章需填写 state_delta=none 及原因")
    for change in changes:
        if not change.get("entity_id"):
            issue(errors, "entity_change_without_id", "entity_changes 缺少稳定 entity_id")
        if _same_state(change.get("state_before"), change.get("state_after")) and row.get("state_delta") != "none":
            issue(errors if explicit else warnings, "unchanged_entity_state", "实体前后状态完全相同，不能仅宣称角色成长")
    if row.get("state_delta") == "none" and not _text(row.get("state_delta_reason")):
        issue(errors if explicit else warnings, "missing_state_delta_reason", "state_delta=none 必须说明为何本章不改变实体状态")
    if _text(row.get("character_choice")) and not changes and not relations:
        issue(errors if explicit else warnings, "choice_without_state_effect", "character_choice 未映射到实体变化或关系变化")
    if not impacts or not any(_contains_causal(row, item) for item in impacts):
        issue(errors if explicit else warnings, "causal_result_unmapped", "causal_result 未映射到 event_impacts")

    temporal = row.get("temporal_anchor") if isinstance(row.get("temporal_anchor"), dict) else {}
    sequence = temporal.get("sequence")
    if sequence is not None:
        try:
            if int(sequence) != chapter:
                issue(errors, "temporal_sequence_mismatch", f"时间序号 {sequence} 与章节 {chapter} 不一致")
        except (TypeError, ValueError):
            issue(errors, "invalid_temporal_sequence", "temporal_anchor.sequence 必须是整数")
    for key in ("before_event", "after_event"):
        value = _text(temporal.get(key))
        match = re.search(r"(?:ch|第)\s*0*(\d+)", value, re.IGNORECASE)
        if match and key == "before_event" and int(match.group(1)) > chapter:
            issue(errors, "temporal_order", "before_event 晚于当前章节")
        if match and key == "after_event" and int(match.group(1)) < chapter:
            issue(errors, "temporal_order", "after_event 早于当前章节")

    for boundary in boundaries:
        reveal = boundary.get("revelation_chapter")
        if reveal is not None:
            try:
                if int(reveal) <= chapter:
                    issue(errors, "future_reveal_leak", f"未来揭示边界 {reveal} 不在当前章节之后")
            except (TypeError, ValueError):
                issue(errors, "invalid_reveal_chapter", "revelation_chapter 必须是整数")
    ref_values = {
        value
        for group in row.get("entity_refs", {}).values()
        for value in _as_list(group)
    } if isinstance(row.get("entity_refs"), dict) else set()
    for relation in relations:
        for key in ("source_entity", "target_entity"):
            if relation.get(key) and relation[key] not in ref_values and not str(relation[key]).startswith("thread_"):
                issue(errors if explicit else warnings, "relation_ref_missing", f"关系引用 {relation[key]} 未出现在 entity_refs")
    for item in visibility:
        if not item.get("entity_id"):
            issue(errors, "visibility_without_id", "entity_visibility 缺少 entity_id")
        reveal = item.get("reveal_boundary")
        if reveal is not None and isinstance(reveal, int) and reveal <= chapter:
            issue(errors, "visibility_reveal_leak", "信息可见性边界不能早于或等于当前章节")
    if inferred:
        issue(warnings, "legacy_entity_inference", "实体状态由旧版 character_choice/causal_result 推断，需在后续粗纲维护时显式确认")
    textures = [
        item for item in _as_list(row.get("invariant_texture"))
        if isinstance(item, dict)
    ]
    texture_obligations = [
        item for item in _as_list(row.get("texture_obligations"))
        if isinstance(item, dict)
    ]
    if not textures or (explicit and not raw_has_texture):
        issue(errors if explicit else warnings, "missing_invariant_texture", "缺少人物稳定纹理锚点")
    if any(change.get("kind") == "character" for change in changes) and (not texture_obligations or (explicit and not raw_has_texture_obligations)):
        issue(errors if explicit else warnings, "missing_texture_obligation", "角色状态变化没有对应的稳定纹理执行任务")
    if explicit and not raw_has_continuity:
        issue(errors, "missing_continuity_snapshot", "显式粗纲缺少跨章 continuity_snapshot")
    known_texture_ids = {
        item.get("entity_id")
        for item in textures
        if item.get("entity_id")
    }
    for obligation in texture_obligations:
        if obligation.get("entity_id") not in known_texture_ids:
            issue(errors if explicit else warnings, "texture_entity_missing", "texture_obligations 引用了不存在的纹理实体")
    return {"errors": errors, "warnings": warnings}


def build_plan_context(row: Dict[str, Any], model: Optional[Dict[str, Any]] = None,
                       meme_continuity_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """供写作 prompt 消费的实体状态边界，避免把整套 world model 塞进上下文。"""
    normalized = ensure_entity_contract(row, model)
    lookup = {item.get("id"): item for item in _model_items(model)}
    refs = normalized.get("entity_refs", {})
    ids = {value for group in refs.values() for value in _as_list(group)}
    entities = []
    for item_id in ids:
        item = lookup.get(item_id, {})
        entities.append({
            "id": item_id,
            "kind": item.get("kind", "unknown"),
            "name": item.get("name", item_id),
            "status": item.get("status", "unresolved"),
            "visibility": item.get("visibility", "unresolved"),
        })
    continuity_state = meme_continuity_state
    if not isinstance(continuity_state, dict):
        continuity_state = row.get("meme_continuity_state")
    character_ids = [str(value) for value in _as_list(refs.get("characters")) if value]
    return {
        "schema_version": ENTITY_SCHEMA_VERSION,
        "state_delta": normalized.get("state_delta"),
        "entity_contract_source": normalized.get("entity_contract_source", {}),
        "temporal_anchor": normalized.get("temporal_anchor", {}),
        "location_state": normalized.get("location_state", {}),
        "entity_refs": refs,
        "entities": entities,
        "entity_changes": normalized.get("entity_changes", []),
        "relation_changes": normalized.get("relation_changes", []),
        "event_impacts": normalized.get("event_impacts", []),
        "entity_visibility": normalized.get("entity_visibility", []),
        "invariant_texture": normalized.get("invariant_texture", []),
        "texture_obligations": normalized.get("texture_obligations", []),
        "continuity_snapshot": normalized.get("continuity_snapshot", {}),
        "state_registry_write": normalized.get("state_registry_write", {}),
        "future_reveal_boundaries": normalized.get("future_reveal_boundaries", []),
        "meme_continuity": build_meme_continuity_context(character_ids, continuity_state),
        "naming_context": build_name_context([str(value) for value in ids if value]),
    }

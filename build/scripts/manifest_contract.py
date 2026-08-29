#!/usr/bin/env python3
"""写作 manifest 的范式合同。

v1.1.0 是章节实体论字段版本；v2.0.0 是 manifest 范式版本。
两者不能混用：前者描述一章有哪些状态变化，后者规定这些状态变化
如何成为写作前的执行边界。
"""

from __future__ import annotations

from typing import Any, Dict, Optional


MANIFEST_SCHEMA_VERSION = "v2.1.0"
ENTITY_OUTLINE_SCHEMA_VERSION = "v1.2.0"
PARADIGM_ID = "entity_state_graph"
PARADIGM_VERSION = "2.1.0"


def build_paradigm_contract(source_targets: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "id": PARADIGM_ID,
        "version": PARADIGM_VERSION,
        "unit_of_planning": "chapter_state_transition",
        "chapter_schema": ENTITY_OUTLINE_SCHEMA_VERSION,
        "execution_order": [
            "load_previous_state",
            "load_invariant_texture",
            "apply_allowed_entity_changes",
            "apply_relation_changes",
            "enforce_visibility_boundaries",
            "verify_event_impacts",
            "verify_texture_signal",
            "write_scene_evidence",
            "persist_next_state",
            "persist_texture_evidence",
        ],
        "required_projections": [
            "temporal_anchor",
            "location_state",
            "entity_refs",
            "entity_changes",
            "relation_changes",
            "event_impacts",
            "entity_visibility",
            "invariant_texture",
            "texture_obligations",
            "continuity_snapshot",
        ],
        "writer_consumers": {
            "must_read": [
                "state_before",
                "state_after",
                "allowed_entity_changes",
                "relation_changes",
                "event_impacts",
                "entity_visibility",
                "invariant_texture",
                "texture_obligations",
                "continuity_snapshot",
            ],
            "must_not_invent": [
                "future_reveal_answer",
                "unplanned_entity_state",
                "unjustified_relation_reversal",
                "unmotivated_personality_break",
            ],
            "must_persist": [
                "visible_action_evidence",
                "knowledge_boundary",
                "chapter_end_state",
                "texture_evidence",
                "state_registry_write",
            ],
        },
        "source_targets": source_targets or {},
    }


def build_manifest_contract(source_targets: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "paradigm": build_paradigm_contract(source_targets),
        "state_transition_policy": {
            "require_explicit_state_delta": True,
            "legacy_inferred_allowed": True,
            "legacy_inferred_is_canon": False,
            "block_on_future_reveal_leak": True,
            "block_on_unmapped_causal_result": True,
            "require_invariant_texture": True,
        },
    }


def is_compatible_manifest(manifest: Dict[str, Any]) -> bool:
    paradigm = manifest.get("paradigm", {})
    return (
        manifest.get("schema_version") == MANIFEST_SCHEMA_VERSION
        and paradigm.get("id") == PARADIGM_ID
        and paradigm.get("version") == PARADIGM_VERSION
        and paradigm.get("chapter_schema") == ENTITY_OUTLINE_SCHEMA_VERSION
    )

#!/usr/bin/env python3
"""实体论粗纲契约回归测试。"""

from __future__ import annotations

import copy
import unittest

from entity_outline_contract import (
    ENTITY_SCHEMA_VERSION,
    ensure_entity_contract,
    stable_entity_id,
    validate_entity_contract,
)


def explicit_row() -> dict:
    protagonist = stable_entity_id("character", "季爽")
    faction = stable_entity_id("faction", "守夜人公会")
    location = stable_entity_id("location", "烬城外环")
    event = stable_entity_id("event", "chapter_0010")
    return {
        "chapter": 10,
        "title": "第十章·证据",
        "type": "调查",
        "core": "主角追查旧记录并发现异常",
        "character_choice": "保留退路，先拿小证据换大信息",
        "causal_result": "主线从传闻变成可追踪对象",
        "hook": "有人已经知道他查到了这里",
        "schema_version": ENTITY_SCHEMA_VERSION,
        "state_delta": "explicit",
        "temporal_anchor": {
            "sequence": 10,
            "story_time": "第十章时段",
            "duration": "本章内",
            "before_event": "ch009",
            "after_event": "ch010",
        },
        "location_state": {
            "location_id": location,
            "before": "封锁",
            "after": "留下可追踪记录",
            "visibility": "active",
        },
        "entity_refs": {
            "characters": [protagonist],
            "factions": [faction],
            "locations": [location],
            "objects": [],
            "events": [event],
            "abilities": [],
        },
        "entity_changes": [{
            "entity_id": protagonist,
            "kind": "character",
            "state_before": {"trust": 0, "known": []},
            "state_after": {"trust": 1, "known": ["旧记录"]},
            "growth_delta": "从只保命转为主动承担可控风险",
            "knowledge_before": [],
            "knowledge_after": ["主线从传闻变成可追踪对象"],
        }],
        "relation_changes": [{
            "source_entity": protagonist,
            "target_entity": faction,
            "relation_before": "未公开接触",
            "relation_after": "被动进入对方视野",
            "cause": "保留退路，先拿小证据换大信息",
        }],
        "event_impacts": [{
            "entity_id": event,
            "impact": "主线从传闻变成可追踪对象",
            "cost": "暴露风险增加",
            "future_obligation": "有人已经知道他查到了这里",
        }],
        "entity_visibility": [{
            "entity_id": faction,
            "visible_to": [protagonist],
            "hidden_from": ["reader"],
            "reveal_boundary": 20,
        }],
        "invariant_texture": [{
            "entity_id": protagonist,
            "entity_kind": "character",
            "name": "季爽",
            "anchors": [{
                "anchor_id": "texture_test_protagonist",
                "kind": "thinking_heuristic",
                "statement": "能借刀绝不亲自动手",
                "allowed_variation": "可在压力下局部让步",
                "forbidden_break": "不得无因正面硬拼",
                "callback_signals": ["先确认退路"],
                "source": "test",
            }],
            "surface_rule": "通过动作显形",
            "continuity_rule": "状态可以变，底色不能无因消失",
            "source": "test",
        }],
        "texture_obligations": [{
            "entity_id": protagonist,
            "anchor_ids": ["texture_test_protagonist"],
            "preferred_surface_mode": "natural_micro_reaction",
            "required_evidence": ["微动作"],
        }],
        "continuity_snapshot": {
            "previous_chapter": 9,
            "state_before": {protagonist: {"last_chapter": 9, "last_choice": "观察"}},
            "carried_entity_ids": [protagonist],
            "source": "test",
        },
        "state_registry_write": {
            protagonist: {"last_chapter": 10, "current_decision": "保留退路"},
        },
        "future_reveal_boundaries": [{
            "thread_id": "thread_001",
            "thread_name": "基地真相",
            "revelation_chapter": 20,
        }],
    }


class EntityOutlineContractTests(unittest.TestCase):
    def test_explicit_contract_passes(self) -> None:
        result = validate_entity_contract(explicit_row(), explicit=True)
        self.assertEqual(result["errors"], [])

    def test_growth_requires_different_state(self) -> None:
        row = explicit_row()
        row["entity_changes"][0]["state_after"] = copy.deepcopy(row["entity_changes"][0]["state_before"])
        result = validate_entity_contract(row, explicit=True)
        self.assertTrue(any(item["category"] == "unchanged_entity_state" for item in result["errors"]))

    def test_temporal_order_is_blocking(self) -> None:
        row = explicit_row()
        row["temporal_anchor"]["before_event"] = "ch011"
        result = validate_entity_contract(row, explicit=True)
        self.assertTrue(any(item["category"] == "temporal_order" for item in result["errors"]))

    def test_future_reveal_boundary_cannot_leak(self) -> None:
        row = explicit_row()
        row["entity_visibility"][0]["reveal_boundary"] = 10
        result = validate_entity_contract(row, explicit=True)
        self.assertTrue(any(item["category"] == "visibility_reveal_leak" for item in result["errors"]))

    def test_causal_result_must_map_to_event_impact(self) -> None:
        row = explicit_row()
        row["event_impacts"][0]["impact"] = "无关的另一件事"
        row["event_impacts"][0]["future_obligation"] = ""
        result = validate_entity_contract(row, explicit=True)
        self.assertTrue(any(item["category"] == "causal_result_unmapped" for item in result["errors"]))

    def test_legacy_outline_is_compatible_but_audited(self) -> None:
        row = {
            "chapter": 3,
            "title": "旧版章节",
            "type": "调查",
            "core": "核对记录",
            "character_choice": "先观察再行动",
            "causal_result": "获得一件实物证据",
            "hook": "有人开始跟踪",
            "location": "烬城外环",
        }
        normalized = ensure_entity_contract(row)
        self.assertEqual(normalized["state_delta"], "legacy_inferred")
        self.assertTrue(normalized["entity_refs"]["characters"])
        result = validate_entity_contract(row, explicit=False)
        self.assertEqual(result["errors"], [])
        self.assertTrue(any(item["category"] == "legacy_entity_inference" for item in result["warnings"]))


if __name__ == "__main__":
    unittest.main()

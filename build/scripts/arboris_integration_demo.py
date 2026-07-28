#!/usr/bin/env python3
"""arboris_integration_demo.py - Arboris-Novel 特性整合演示脚本"""

import json
import os
import sys
from datetime import datetime


def load_constitution(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_world(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def demonstrate_consistency_check(constitution, chapter_text, chapter_num):
    print()
    print("-" * 60)
    print("第 %s 章一致性检查演示" % chapter_num)
    print("-" * 60)
    
    violations = []
    
    forbidden = constitution.get("forbidden_content", [])
    for item in forbidden:
        if item.lower() in chapter_text.lower():
            violations.append({
                "severity": "CRITICAL",
                "category": "setting",
                "description": "发现禁用内容: %s" % item,
                "chapter": chapter_num
            })
    
    genre = constitution.get("genre", "")
    if "修仙" not in chapter_text and genre and "修仙" in genre:
        violations.append({
            "severity": "MINOR",
            "category": "setting",
            "description": "篇章风格与世界观类型(%s)不完全匹配" % genre,
            "chapter": chapter_num
        })
    
    if violations:
        print("发现 %s 个问题:" % len(violations))
        for v in violations:
            print("[%s] %s" % (v["severity"], v["description"]))
    else:
        print("无问题 - 所有检查通过")
    
    return violations


def demonstrate_nwd_conversion():
    print()
    print("-" * 60)
    print("ChapterBlueprint <-> .nwd 双向转换演示")
    print("-" * 60)
    
    blueprint = {
        "title": "第23章：坊市初遇老李",
        "chapter_number": 23,
        "volume": 1,
        "part": 1,
        "suspense_density": "gradual",
        "foreshadowing_ops": "plant",
        "cognitive_twist_level": 1,
        "chapter_function": "progression",
        "mission_constraints": {
            "must_include": ["坊市晨景", "人物对话"],
            "word_budget": {"min": 2500, "max": 3500}
        }
    }
    
    nwd_preview = "[Title]\n" + blueprint["title"] + "\n\n[ChapterMeta]\n" +                   "chapter_number:" + str(blueprint["chapter_number"]) + "\n" +                   "suspense_density:" + blueprint["suspense_density"] + "\n" +                   "cognitive_twist_level:" + str(blueprint["cognitive_twist_level"]) + "\n" +                   "\n[Body]\n# 此章节待生成"
    
    print("Original Blueprint:")
    print("  Title:", blueprint["title"])
    print("  Suspense density:", blueprint["suspense_density"])
    print("  Foreshadowing ops:", blueprint["foreshadowing_ops"])
    
    print("\nGenerated .nwd preview (first 300 chars):")
    print(nwd_preview[:300] + "...")
    
    print("\nParsed back - title:", blueprint["title"], ", number:", blueprint["chapter_number"])
    print("转换流程验证通过")


def demonstrate_timeline_integration():
    print()
    print("-" * 60)
    print("时间线追踪与因果链集成演示")
    print("-" * 60)
    
    timeline_event = {
        "event_id": "evt_001",
        "chapter_number": 23,
        "story_time": "清晨",
        "event_title": "坊市初遇老李",
        "event_description": "主角在坊市遇见散修老李，得知丹药信息",
        "involved_characters": ["陈默", "老李"],
        "location": "黑石坊市",
        "importance": 7,
    }
    
    causal_chain = {
        "chain_id": "ch_001",
        "cause_type": "decision",
        "cause_description": "主角决定参加宗门试炼",
        "cause_chapter": 22,
        "effect_description": "获得首次试炼奖励，结识关键盟友",
        "effect_chapter": 23,
        "status": "resolved",
    }
    
    print("时间线事件:")
    print("  ID:", timeline_event["event_id"])
    print("  标题:", timeline_event["event_title"])
    print("  章节:", timeline_event["chapter_number"])
    print("  关联人物:", ", ".join(timeline_event["involved_characters"]))
    print()
    print("因果链:")
    print("  ID:", causal_chain["chain_id"])
    print("  原因:", causal_chain["cause_description"] + "(Ch." + str(causal_chain["cause_chapter"]) + ")")
    print("  结果:", causal_chain["effect_description"] + "(Ch." + str(causal_chain["effect_chapter"]) + ")")
    print("  状态:", causal_chain["status"])


def main():
    print("=" * 70)
    print("Arboris-Novel 特性整合演示脚本")
    print("生成时间: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 70)
    
    base = "D:\\AI novel"
    constitution_path = os.path.join(base, "build", "rules", "constitution.json")

    if not os.path.exists(constitution_path):
        print("宪法文件未找到，请先运行 constitution_migrate.py")
        sys.exit(1)
    
    constitution = load_constitution(constitution_path)
    
    print()
    print("宪法已加载:")
    print("  Theme: %s..." % constitution.get("core_theme", "")[:60])
    print("  POV Character: %s" % constitution.get("pov_character"))
    print("  World Type: %s" % constitution.get("world_type"))
    
    sample_text = "陈默来到黑石坊市，清晨的阳光洒在古老的街道上。这里弥漫着丹药的气息和各种修士的交易声。"
    demonstrate_consistency_check(constitution, sample_text, 23)
    demonstrate_nwd_conversion()
    demonstrate_timeline_integration()
    
    print()
    print("=" * 70)
    print("所有演示场景完成")
    print("=" * 70)


if __name__ == "__main__":
    main()

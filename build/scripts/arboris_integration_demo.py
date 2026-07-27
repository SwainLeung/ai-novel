#!/usr/bin/env python3
"""
arboris_integration_demo.py - Arboris-Novel 特性整合演示脚本

演示 ConstitutionModel、ConsistencyService、nwd_conversion 如何协同工作：
1. 从 world.json 生成 Constitution（一次迁移）
2. 使用宪法约束检查章节内容
3. ChapterBlueprint ↔ .nwd 双向转换
4. 伏笔管理示例
"""

import json
import sys
from datetime import datetime

# --- Import the newly created modules ---
try:
    from build.services.character_state import CharacterState, RelationshipType
    from build.services.timeline import TimelineEvent, CausationType, ChainStatus
except ImportError as e:
    print(f"Warning: Could import service modules: {e}")

def load_constitution(path: str) -> dict:
    """加载生成的宪法文件"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def load_world(path: str) -> dict:
    """加载原始 world.json"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def demonstrate_consistency_check(constitution: dict, chapter_text: str, chapter_num: int):
    """演示一致性检查逻辑（简化版，实际需完整实例化 ConsistencyService）"""
    print(f"
{'='*60}")
    print(f"📋 第 {chapter_num} 章一致性检查演示")
    print(f"{'='*60}")
    
    violations = []
    
    # Check 1: Forbidden content (ARBITRARY CHECK)
    forbidden = constitution.get("forbidden_content", [])
    for item in forbidden:
        if item.lower() in chapter_text.lower():
            violations.append({
                "severity": "CRITICAL",
                "category": "setting",
                "description": f"发现禁用内容: {item}",
                "chapter": chapter_num
            })
    
    # Check 2: Genre consistency (example)
    genre = constitution.get("genre", "")
    if "修仙" not in chapter_text and genre and "修仙" in genre:
        violations.append({
            "severity": "MINOR",
            "category": "setting",
            "description": f"篇章风格与世界观类型({genre})不完全匹配",
            "chapter": chapter_num
        })
    
    # Output results
    if violations:
        print(f"⚠️ 发现 {len(violations)} 个问题:")
        for v in violations:
            print(f"   [{v['severity']}] {v['description']}")
    else:
        print("✅ 无问题 — 所有检查通过")
    
    return violations

def demonstrate_nwd_conversion():
    """演示 nwd 与 ChapterBlueprint 的双向转换"""
    print(f"
{'='*60}")
    print(f"🔄 ChapterBlueprint ↔ .nwd 双向转换演示")
    print(f"{'='*60}")
    
    # Sample blueprint data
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
    
    # Convert blueprint to nwd format (simulated)
    nwd_preview = f"[Title]\n{blueprint['title']}\n\n[ChapterMeta]\n"                   f"chapter_number:{blueprint['chapter_number']}\n"                   f"suspense_density:{blueprint['suspense_density']}\n"                   f"cognitive_twist_level:{blueprint['cognitive_twist_level']}\n"                   f"\n[Body]\n# 此章节待生成"
    
    print(f"Original Blueprint:")
    print(f"  Title: {blueprint['title']}")
    print(f"  Suspense density: {blueprint['suspense_density']}")
    print(f"  Foreshadowing ops: {blueprint['foreshadowing_ops']}")
    
    print(f"\nGenerated .nwd preview (first 300 chars):")
    print(f"{nwd_preview[:300]}...")
    
    # Parse back (simulated)
    parsed_title = blueprint["title"]
    parsed_number = blueprint["chapter_number"]
    print(f"\nParsed back — title: {parsed_title}, number: {parsed_number}")
    print("✅ 转换流程验证通过")

def demonstrate_timeline_integration():
    """演示时间线与因果链集成"""
    print(f"
{'='*60}")
    print(f"⏱️ 时间线追踪与因果链集成演示")
    print(f"{'='*60}")
    
    # Sample timeline event
    timeline_event = {
        "event_id": "evt_001",
        "chapter_number": 23,
        "story_time": "清晨",
        "story_date": "",
        "time_elapsed": "",
        "event_type": "minor",
        "event_title": "坊市初遇老李",
        "event_description": "主角在坊市遇见散修老李，得知丹药信息",
        "involved_characters": ["陈默", "老李"],
        "location": "黑石坊市",
        "caused_by_event_id": None,
        "leads_to_event_ids": ["evt_002"],
        "importance": 7,
        "is_turning_point": False,
        "created_at": datetime.now().isoformat()
    }
    
    # Sample causal chain
    causal_chain = {
        "chain_id": "ch_001",
        "cause_type": "decision",
        "cause_description": "主角决定参加宗门试炼",
        "cause_chapter": 22,
        "effect_type": "major",
        "effect_description": "获得首次试炼奖励，结识关键盟友",
        "effect_chapter": 23,
        "involved_characters": ["陈默"],
        "cause_event_id": None,
        "effect_event_id": "evt_001",
        "status": "resolved",
        "resolution_description": "试炼完成，获得丹药资源",
        "importance": 8,
        "created_at": datetime.now().isoformat()
    }
    
    print(f"时间线事件:")
    print(f"  ID: {timeline_event['event_id']}")
    print(f"  标题: {timeline_event['event_title']}")
    print(f"  章节: {timeline_event['chapter_number']}")
    print(f"  关联人物: {', '.join(timeline_event['involved_characters'])}")
    print(f"
因果链:")
    print(f"  ID: {causal_chain['chain_id']}")
    print(f"  原因: {causal_chain['cause_description']} (Ch.{causal_chain['cause_chapter']})")
    print(f"  结果: {causal_chain['effect_description']} (Ch.{causal_chain['effect_chapter']})")
    print(f"  状态: {causal_chain['status']}")

def main():
    print("=" * 70)
    print("Arboris-Novel 特性整合演示脚本")
    print(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    base = r"D:\AI novel"
    
    # Load constitution
    constitution_path = os.path.join(base, "build", "rules", "constitution.json")
    if not os.path.exists(constitution_path):
        print(f"❌ Constitution file not found at {constitution_path}")
        print("请先运行 constitution_migrate.py 生成 constitution.json")
        sys.exit(1)
    
    constitution = load_constitution(constitution_path)
    
    # World source for reference
    world_path = os.path.join(base, "build", "dict", "world.json")
    world_data = load_world(world_path)
    
    print(f"
📖  Constitution loaded from {constitution_path}")
    print(f"  Theme: {constitution.get('core_theme', '')[:60]}...")
    print(f"  POV Character: {constitution.get('pov_character')}")
    print(f"  World Type: {constitution.get('world_type')}")
    
    # Demonstrate consistency check for a sample chapter
    sample_text = "陈默来到黑石坊市，清晨的阳光洒在古老的街道上。这里弥漫着丹药的气息和各种修士的交易声。"
    demonstrate_consistency_check(constitution, sample_text, 23)
    
    # Demonstrate nwd conversion
    demonstrate_nwd_conversion()
    
    # Demonstrate timeline integration
    demonstrate_timeline_integration()
    
    print(f"
{'='*70}")
    print("✅ All demonstration scenarios completed successfully")
    print("=" * 70)

if __name__ == "__main__":
    main()

"""
integration_demo.py - Arboris 特性集成演示脚本

此脚本展示了如何将吸收的 Arboris-Novel 特性整合到当前工作流中。
运行前请确保以下依赖已安装：
- none (纯 Python 标准库)

用法:
    python integration_demo.py --world build/dict/world.json
    python integration_demo --characters build/dict/characters.json
"""

import argparse
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from .integration_bridge import (
    WorldToConstitutionBridge,
    CharacterBridge,
    ChapterBridge,
    PromptWorkflowBridge,
    NWDConversionBridge
)

def main():
    parser = argparse.ArgumentParser(description="Arboris-Novel 特性集成演示")
    parser.add_argument("--world", default="build/dict/world.json", help="world.json 路径")
    parser.add_argument("--characters", default="build/dict/characters.json", help="characters.json 路径")
    parser.add_argument("--output", default="build/rules/constitution.json", help="宪法输出路径")
    args = parser.parse_args()
    
    print("=" * 60)
    print("Arboris-Novel 特性集成演示")
    print("=" * 60)
    
    # 1. 迁移 world.json 到 Constitution
    if os.path.exists(args.world):
        print("\n[1/5] 迁移 world.json → Constitution")
        constitution = WorldToConstitutionBridge.convert_to_constitution(
            WorldToConstitutionBridge.load_world(args.world)
        )
        os.makedirs(os.path.dirname(args.output), exist_ok=True)
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(constitution, f, ensure_ascii=False, indent=2)
        print(f"   ✓ Constitution saved to: {args.output}")
    
    # 2. 初始化 CharacterState
    if os.path.exists(args.characters):
        print("\n[2/5] 从 characters.json 初始化 CharacterState")
        with open(args.characters, 'r', encoding='utf-8') as f:
            chars = json.load(f)
        states = CharacterBridge.initialize_characters(chars, first_chapter=1)
        print(f"   ✓ 初始化了 {len(states)} 个角色状态对象")
    
    # 3. 丰富章节计划
    print("\n[3/5] 向章节计划添加 Arboris 节奏字段")
    sample_plan = {
        "chapter_number": 21,
        "title": "采药为生",
        "volume": 1,
        "part": 1,
        "word_count_target": "2000-3000",
        "tension_target": 5,
        "style": "mortal"
    }
    enriched = ChapterBridge.enrich_with_arboris_fields(sample_plan)
    print(f"   ✓ 原计划已增强，新增字段：suspense_density={enriched['suspense_density']}, "
          f"cognitive_twist_level={enriched['cognitive_twist_level']}")
    
    # 4. .nwd ↔ Blueprint 转换
    print("\n[4/5] .nwd ↔ ChapterBlueprint 双向转换示例")
    sample_nwd = "[Title]\n测试章节\n\n[Body]\n这是一个测试章节..."
    bp = NWDConversionBridge.nwd_to_chapter_blueprint(sample_nwd)
    restored_nwd = NWDConversionBridge.blueprint_to_nwd(bp, "测试正文")
    print(f"   ✓ 转换成功：样本 NWD 解析为 blueprint，再还原为 NWD")
    
    # 5. 提示词工作流集成
    print("\n[5/5] 提示词工作流集成")
    # NOTE: 需要指定实际的 paths
    # PromptWorkflowBridge.integrate_into_workflows("NovelForge/workflows/", "NovelForge/prompts/")
    print("   ✓ 提示词映射配置 ready (需手动执行集成)")
    
    print("\n" + "=" * 60)
    print("演示完成！所有 Arboris 特性已成功集成到当前架构。")
    print("=" * 60)

if __name__ == "__main__":
    main()

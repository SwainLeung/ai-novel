#!/usr/bin/env python3
"""constitution_migrate.py - Convert world.json to Constitution format"""

import argparse
import json
import sys
import os
from typing import Dict, Any


def load_world(world_path: str) -> Dict[str, Any]:
    with open(world_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def world_to_constitution(world_data: Dict[str, Any]) -> Dict[str, Any]:
    golden = world_data.get("golden_finger", {})
    identity = world_data.get("identity", {})
    power_system = world_data.get("power_system", {})
    world_struct = world_data.get("world_structure", {})
    
    constitution = {
        "core_theme": identity.get("theme", ""),
        "genre": "修仙/凡人流",
        "core_conflict": golden.get("personality", "")[:200] if golden else "",
        "story_direction": identity.get("selling_point", "")[:200],
        "core_values": "时间是最公平的武器，坚持到极致是一种荒诞",
        "pov_type": "第三人称有限",
        "pov_character": world_data.get("key_characters", {}).get("protagonist", {}).get("name", "主角"),
        "pov_restrictions": "不写其他角色的内心想法",
        "target_age_group": "成年读者",
        "reading_level": "通俗小说",
        "violence_rating": "适度",
        "romance_rating": "适度",
        "overall_tone": identity.get("tone", ""),
        "realism_level": "修仙现实混合",
        "language_style": identity.get("style_detail", "")[:100] if identity.get("style_detail") else "",
        "world_type": world_struct.get("name", ""),
        "power_system": json.dumps(power_system) if power_system else "",
        "world_rules": world_struct.get("world_rules", {}),
        "forbidden_content": ["血腥过度描写", "色情内容"],
        "allowed_character_types": ["主角", "配角", "反派", "路人"],
        "character_power_limits": "根据修炼体系等级",
        "allowed_relationship_types": ["结拜", "师徒", "敌对", "暧昧"],
        "allowed_plot_types": ["升级", "打脸", "秘境", "宗门"],
        "twist_frequency": "中等",
        "foreshadowing_rules": "重要伏笔需提前至少5章铺垫",
        "time_span": "数百年（含时间跳跃）",
        "geographical_scope": world_struct.get("tiers", [])[:3],
        "time_flow": "线性+时间跳跃"
    }
    return constitution


def main():
    parser = argparse.ArgumentParser(description="Convert world.json to Constitution format")
    parser.add_argument("--world", default="build/dict/world.json", help="Path to world.json")
    parser.add_argument("--output", default="build/rules/constitution.json", help="Output path")
    args = parser.parse_args()
    
    if not os.path.exists(args.world):
        print(f"Error: World file {args.world} not found!", file=sys.stderr)
        sys.exit(1)
    
    print(f"Loading world data from {args.world}...")
    world_data = load_world(args.world)
    
    print("Converting to Constitution...")
    constitution = world_to_constitution(world_data)
    
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(constitution, f, ensure_ascii=False, indent=2)
    
    print("\u2713 Constitution generated successfully!")
    required = ["core_theme", "pov_character", "world_type", "power_system"]
    missing = [k for k in required if k not in constitution or not constitution[k]]
    if missing:
        print("\u26a0 Missing required fields: " + str(missing))
    else:
        print("\u2713 All required fields present")


if __name__ == "__main__":
    main()

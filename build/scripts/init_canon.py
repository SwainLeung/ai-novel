#!/usr/bin/env python3
"""初始化 canon/ 目录：从 Director 输出提取结构化数据"""
import json
import sys
sys.stdout.reconfigure(encoding='utf-8')

BASE = "D:/AI novel"

# 1. 角色档案
with open(f"{BASE}/build/director/output/step-2.json", 'r', encoding='utf-8') as f:
    chars = json.load(f)

prot = chars['protagonist']
canon_char = {
    prot['name']: {
        'full_name': prot['name'],
        'personality': prot['personality'],
        'golden_finger': prot.get('golden_finger', {}),
        'background': prot['background'],
        'goal': prot['goal'],
        'flaw': prot['flaw'],
        'abilities': prot['starting_abilities'],
        'character_arc': prot.get('character_arc', {}),
    }
}

for group_name in ['allies', 'antagonists', 'mentors', 'neutrals']:
    for c in chars.get('main_characters', {}).get(group_name, []):
        canon_char[c['name']] = {
            'full_name': c['name'],
            'role': c.get('role', ''),
            'personality': c.get('personality', []),
            'power_range': c.get('power_range', ''),
            'arc_summary': c.get('arc_summary', ''),
            'chapter_range': c.get('chapter_range_visible', [0, 2000]),
            'group': group_name,
        }

with open(f"{BASE}/build/canon/characters/all.json", 'w', encoding='utf-8') as f:
    json.dump(canon_char, f, ensure_ascii=False, indent=2)
print(f"✓ canon/characters: {len(canon_char)} 个角色")

# 2. 地点档案
with open(f"{BASE}/build/pages/framing.json", 'r', encoding='utf-8') as f:
    framing = json.load(f)

canon_locs = {}
for tier in framing.get('map_tiers', []):
    for loc in tier.get('key_locations', []):
        canon_locs[loc] = {
            'name': loc,
            'tier': tier['tier'],
            'description': tier.get('description', ''),
        }
with open(f"{BASE}/build/canon/locations/all.json", 'w', encoding='utf-8') as f:
    json.dump(canon_locs, f, ensure_ascii=False, indent=2)
print(f"✓ canon/locations: {len(canon_locs)} 个地点")

# 3. 事件时间线（从 volume-outline）
with open(f"{BASE}/build/pages/arc-outline.json", 'r', encoding='utf-8') as f:
    arcs = json.load(f)

events = []
for a in arcs.get('arcs', []):
    for s in a.get('stages', []):
        events.append({
            'stage': s['title'],
            'chapter_range': s.get('chapter_range', []),
            'conflict': s.get('main_conflict', ''),
            'climax_chapter': s.get('climax_chapter'),
        })
with open(f"{BASE}/build/canon/events/timeline.json", 'w', encoding='utf-8') as f:
    json.dump(events, f, ensure_ascii=False, indent=2)
print(f"✓ canon/events: {len(events)} 个事件节点")

print("\n✓ canon/ 初始化完成")

# -*- coding: utf-8 -*-
"""查看 volume-outline 卷1全部 parts 与 arc-outline 第二篇信息"""
import json, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

d = json.load(open(r'D:\AI novel\build\pages\volume-outline.json', encoding='utf-8'))
for v in d.get('volumes', []):
    print(f"VOL {v.get('volume_number')}: {v.get('title')} range={v.get('chapter_range')}")
    for p in v.get('parts', []):
        print(f"  part{p.get('part_number')} [{p.get('chapter_range')}] {p.get('title')}")
        mc = p.get('main_conflict', '')
        print(f"    conflict: {mc[:120]}")
    print()

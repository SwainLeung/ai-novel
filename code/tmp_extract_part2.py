# -*- coding: utf-8 -*-
"""提取第二篇规划依据：arc-outline part2、volume-outline 卷1、plot-threads、arc-1 README"""
import json, io, sys, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

print('='*20, 'arc-outline part2', '='*20)
d = json.load(open(r'D:\AI novel\build\pages\arc-outline.json', encoding='utf-8'))
p2 = [p for p in d['volumes'][0]['parts'] if p['part_number'] == 2][0]
print(json.dumps(p2, ensure_ascii=False, indent=1))

print()
print('='*20, 'volume-outline 卷1', '='*20)
d2 = json.load(open(r'D:\AI novel\build\pages\volume-outline.json', encoding='utf-8'))
v1 = [v for v in d2['volumes'] if v['volume_number'] == 1][0]
print(json.dumps(v1, ensure_ascii=False, indent=1))

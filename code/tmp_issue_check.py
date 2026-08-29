# -*- coding: utf-8 -*-
"""查看 ch101-103 问题明细"""
import io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\AI novel\build\scripts')
import quality_gate_v2 as qg

for n in (102, 103):
    path = rf'D:\AI novel\build\content\chapters\ch{n:03d}.nwd'
    print(f'=== ch{n:03d} ===')
    res = qg.process_chapter_with_quality(path)
    print('score:', res.get('score'))
    for it in res.get('issues', []):
        print(' ', it.get('level'), it.get('category'), '|', it.get('message'))
    print()

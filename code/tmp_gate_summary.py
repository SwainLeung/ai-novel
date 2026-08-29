# -*- coding: utf-8 -*-
"""临时脚本：汇总 ch067-100 质量报告问题"""
import json, io, sys, glob, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
d = r'D:\AI novel\build\output\stats'
for n in range(67, 101):
    f = os.path.join(d, f'ch{n:03d}_quality.json')
    if not os.path.exists(f):
        print(f'ch{n}: NO REPORT'); continue
    r = json.load(open(f, encoding='utf-8'))
    cats = [i['category'] for i in r['issues']]
    msgs = [i['message'] for i in r['issues'] if i['level'] != 'INFO']
    print(f"ch{n:03d} {r['word_count']:>4}字 {r['score']:>3}分 | {'; '.join(cats)}")
    for m in msgs:
        print(f"    - {m}")

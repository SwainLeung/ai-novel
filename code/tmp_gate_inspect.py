# -*- coding: utf-8 -*-
"""临时脚本：查看 quality_gate_v2.py 的字数评分与 PASS 逻辑"""
import re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
src = open(r'D:\AI novel\build\scripts\quality_gate_v2.py', encoding='utf-8').read()
# 找与字数/评分相关的代码段
for kw in ['word', '字数', 'score', 'PASS', 'pass']:
    print(f'===== 关键字: {kw} =====')
    for m in re.finditer(kw, src):
        s = max(0, m.start()-150); e = min(len(src), m.end()+150)
        print(src[s:e].replace('\n', ' '))
        print('---')

# -*- coding: utf-8 -*-
"""提取 plot-threads 各伏笔线前200章节点 + arc-1 README 第二篇"""
import json, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

print('='*20, 'plot-threads (前200章相关)', '='*20)
d = json.load(open(r'D:\AI novel\build\pages\plot-threads.json', encoding='utf-8'))
threads = d if isinstance(d, list) else d.get('threads', [])
for t in threads:
    name = t.get('name') or t.get('thread') or '?'
    nodes = t.get('nodes') or t.get('beats') or t.get('checkpoints') or []
    relevant = [n for n in nodes if isinstance(n, (dict, list, str)) and str(n).find('200') >= 0 or True]
    # 简化：直接打印原始结构前 400 字
    print(f'--- {name} ---')
    print(json.dumps(t, ensure_ascii=False, indent=1)[:600])
    print()

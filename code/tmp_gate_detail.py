# -*- coding: utf-8 -*-
"""临时脚本：调用 process_chapter_with_quality 输出 ch077/079/083/095/100 问题"""
import re, io, sys, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\AI novel\build\scripts')
import quality_gate_v2 as qg

for n in (77, 79, 83, 95, 100):
    path = rf'D:\AI novel\build\content\chapters\ch{n:03d}.nwd'
    print(f'=== ch{n:03d} ===')
    res = qg.process_chapter_with_quality(path)
    # 打印结构
    if isinstance(res, dict):
        for k, v in res.items():
            if k in ('issues', 'problems', 'warnings', 'details', 'checks'):
                print(f'  {k}:')
                for it in v:
                    print('   ', it)
            else:
                print(f'  {k}: {str(v)[:200]}')
    else:
        print('  type:', type(res), str(res)[:1500])
    print()

# -*- coding: utf-8 -*-
"""临时脚本：dump quality_gate_v2.py 关键函数"""
import io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
src = open(r'D:\AI novel\build\scripts\quality_gate_v2.py', encoding='utf-8').read()
import re
# 提取 calculate_score 和 check_* 函数定义
for name in ['calculate_score', 'check_word_count', 'detect_chapter_hook', 'check_dialog', 'check_basic', 'evaluate', 'process_chapter']:
    m = re.search(rf'def {name}\(.*?(?=\ndef |\Z)', src, re.S)
    if m:
        print(f'===== {name} =====')
        print(m.group(0)[:3000])
        print()

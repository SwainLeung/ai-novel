# -*- coding: utf-8 -*-
"""临时脚本：检查 ch067-100 开头钩子词命中与 Body 字数"""
import re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

HOOK_PATTERNS = [r'突然', r'怎么会', r'为什么', r'难道', r'究竟', r'万万没想到', r'意外', r'震惊', r'苏醒[过]?\s*[后发]', r'头痛', r'穿越', r'系统', r'金手指', r'面板']

for n in range(67, 101):
    t = open(r'D:\AI novel\build\content\chapters\ch%03d.nwd' % n, encoding='utf-8').read()
    b = t.split('[Body]')[1]
    c = len(re.findall(r'[\u4e00-\u9fff]', b))
    first500 = b[:500]
    hit = [p for p in HOOK_PATTERNS if re.search(p, first500)]
    print(f"ch{n:03d} {c:>4}字 hook={'Y' if hit else 'N'} {hit if hit else ''}")

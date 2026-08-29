# -*- coding: utf-8 -*-
"""临时脚本：提取 ch050-066 的标题/StoryBoard/Notes"""
import re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = r'D:\AI novel\build\content\chapters'
for n in range(50, 67):
    f = f'{BASE}\\ch{n:03d}.nwd'
    try:
        txt = open(f, encoding='utf-8').read()
    except FileNotFoundError:
        continue
    m = re.search(r'\[Title\]\s*(.+?)\s*\[ChapterMeta\]', txt, re.S)
    title = m.group(1).strip() if m else '?'
    sb = re.search(r'\[StoryBoard\]\s*plot_type:\s*(.+?)\s*description:\s*(.+?)\s*\[Scenes\]', txt, re.S)
    pt = sb.group(1).strip() if sb else '?'
    desc = sb.group(2).strip()[:120] if sb else '?'
    notes = re.search(r'\[Notes\]\s*(.+?)\s*\[Body\]', txt, re.S)
    ns = notes.group(1).strip().replace('\n', ' | ') if notes else ''
    print(f'=== ch{n} [{pt}] {title}')
    print(f'    desc: {desc}')
    print(f'    notes: {ns}')

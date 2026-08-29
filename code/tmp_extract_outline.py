# -*- coding: utf-8 -*-
"""临时脚本：提取卷1第一篇 ch067-100 规划信息"""
import json, sys

d = json.load(open(r'D:\AI novel\build\pages\arc-outline.json', encoding='utf-8'))
v1 = d['volumes'][0]
p1 = v1['parts'][0]
print('PART1 title:', p1['title'])
print('range:', p1['chapter_range'])
print('main_conflict:', p1['main_conflict'])
print('climax_chapter:', p1.get('climax_chapter'))
plans = p1.get('chapter_plans', [])
print('chapter_plans count:', len(plans))
for p in plans:
    if p['ch'] >= 60:
        print(' -', p['ch'], p['title_suggestion'], '|', p['plot_type'], '|', p.get('word_target'))
print('=== keys in part1:', list(p1.keys()))

# -*- coding: utf-8 -*-
"""临时脚本：检查 ch067-100 禁止词"""
import glob, re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
pats = ['试图', '仿佛', '映入眼帘', '这说明', '这意味着', '他明白了', '这就是', '他意识到', '他感到', '—', '–']
bad = 0
files = sorted(glob.glob(r'D:\AI novel\build\content\chapters\ch0[6-9]*.nwd')) + \
        sorted(glob.glob(r'D:\AI novel\build\content\chapters\ch10*.nwd'))
for f in files:
    t = open(f, encoding='utf-8').read()
    hits = [p for p in pats if p in t]
    if hits:
        print(f.split('\\')[-1], hits)
        bad += 1
print('bad files:', bad)

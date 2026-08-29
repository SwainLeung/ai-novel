# -*- coding: utf-8 -*-
"""临时脚本：统计 ch067-100 Body 中文字数"""
import re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
for n in range(67, 101):
    t = open(r'D:\AI novel\build\content\chapters\ch%03d.nwd' % n, encoding='utf-8').read()
    b = t.split('[Body]')[1]
    c = len(re.findall(r'[\u4e00-\u9fff]', b))
    print(n, c)

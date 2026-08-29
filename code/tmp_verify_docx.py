# -*- coding: utf-8 -*-
"""验证关键章节 docx 内容为最新版"""
import zipfile, re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

for n in (77, 79, 81, 83, 95, 100):
    z = zipfile.ZipFile(rf'D:\AI novel\drafts\ch{n:03d}.docx')
    xml = z.read('word/document.xml').decode('utf-8')
    t = ''.join(re.findall(r'<w:t[^>]*>(.*?)</w:t>', xml, re.S))
    print(f'ch{n:03d} chars={len(t)} tail={t[-45:].strip()!r}')

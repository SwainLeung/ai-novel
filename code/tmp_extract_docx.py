# -*- coding: utf-8 -*-
"""从 drafts/ch077.docx 提取正文，恢复 ch077.nwd"""
import zipfile, re, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

p = r'D:\AI novel\drafts\ch077.docx'
z = zipfile.ZipFile(p)
xml = z.read('word/document.xml').decode('utf-8')
# 提取段落（按 w:p 分）
paras = re.findall(r'<w:p[ >].*?</w:p>', xml, re.S)
lines = []
for para in paras:
    texts = re.findall(r'<w:t[^>]*>(.*?)</w:t>', para, re.S)
    line = ''.join(texts).strip()
    if line:
        lines.append(line)
body = '\n\n'.join(lines)
print('paras:', len(lines), 'chars:', len(body))
with open(r'D:\AI novel\code\tmp_ch077_body.txt', 'w', encoding='utf-8') as f:
    f.write(body)
print('saved. head:')
print(body[:300])

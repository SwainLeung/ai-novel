# -*- coding: utf-8 -*-
"""将第二篇粗纲 part2-ch101-200-plan.md 转成 Word 文档输出到 drafts/（zipfile 构建，无第三方依赖）"""
import re, io, sys, os, shutil, zipfile
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

SRC = r'D:\AI novel\docs\arcs\arc-1\part2-ch101-200-plan.md'
DST = r'D:\AI novel\drafts\part2-ch101-200-plan.docx'

def esc(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def build_docx(md_text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>''')
        zf.writestr('_rels/.rels', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>''')
        zf.writestr('word/_rels/document.xml.rels', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>''')
        parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                 '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
                 '<w:body>']
        for line in md_text.split('\n'):
            line = line.rstrip()
            if not line.strip():
                continue
            if line.startswith('# '):
                parts.append(f'<w:p><w:pPr><w:jc w:val="center"/><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:pPr><w:r><w:rPr><w:b/><w:sz w:val="36"/></w:rPr><w:t xml:space="preserve">{esc(line[2:])}</w:t></w:r></w:p>')
            elif line.startswith('## '):
                parts.append(f'<w:p><w:pPr><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:pPr><w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr><w:t xml:space="preserve">{esc(line[3:])}</w:t></w:r></w:p>')
            elif line.startswith('|'):
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                if all(re.fullmatch(r'[\s\-:|]+', c) for c in cells):
                    continue
                parts.append('<w:p><w:r><w:t xml:space="preserve">' + esc(' | '.join(cells)) + '</w:t></w:r></w:p>')
            elif line.startswith('- '):
                parts.append(f'<w:p><w:r><w:t xml:space="preserve">{esc("• " + line[2:])}</w:t></w:r></w:p>')
            elif line.startswith('> '):
                parts.append(f'<w:p><w:pPr><w:ind w:left="360"/></w:pPr><w:r><w:t xml:space="preserve">{esc(line[2:])}</w:t></w:r></w:p>')
            else:
                parts.append(f'<w:p><w:r><w:t xml:space="preserve">{esc(line)}</w:t></w:r></w:p>')
        parts.append('</w:body></w:document>')
        zf.writestr('word/document.xml', '\n'.join(parts))
    return buf.getvalue()

md_text = open(SRC, encoding='utf-8').read()
data = build_docx(md_text)
with open(DST, 'wb') as f:
    f.write(data)
shutil.copy2(SRC, r'D:\AI novel\drafts\part2-ch101-200-plan.md')
print(f'DOCX -> {DST} ({len(data)//1024}KB)')
print('MD   -> drafts/part2-ch101-200-plan.md 已复制')

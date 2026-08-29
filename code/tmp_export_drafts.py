# -*- coding: utf-8 -*-
"""临时脚本：将 build/content/chapters/*.nwd 逐章生成 Word 文档到 drafts/
命名: ch001.docx 等。复用 export_pipeline 的 zipfile 构建方式（无第三方依赖）。
"""
import io, os, re, sys, zipfile, glob

sys.stdout.reconfigure(encoding='utf-8')

CHAPTERS = r'D:\AI novel\build\content\chapters'
DRAFTS = r'D:\AI novel\drafts'
os.makedirs(DRAFTS, exist_ok=True)

def parse_nwd(path):
    txt = open(path, encoding='utf-8').read()
    title_m = re.search(r'\[Title\]\s*(.+?)\s*\[ChapterMeta\]', txt, re.S)
    title = title_m.group(1).strip() if title_m else ''
    body_m = re.search(r'\[Body\]\s*(.+?)\s*$', txt, re.S)
    body = body_m.group(1).strip() if body_m else ''
    return title, body

def build_docx(title, body):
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
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
</Relationships>''')
        parts = []
        parts.append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>')
        parts.append('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                     'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                     'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                     '<w:body>')
        # 标题居中
        parts.append('<w:p><w:pPr><w:jc w:val="center"/><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:pPr>'
                     f'<w:r><w:rPr><w:b/><w:sz w:val="32"/></w:rPr><w:t xml:space="preserve">{title}</w:t></w:r>'
                     '</w:p>')
        parts.append('<w:p><w:br/></w:p>')
        for line in body.split('\n'):
            line = line.strip()
            if line:
                parts.append(f'<w:p><w:r><w:t xml:space="preserve">    {line}</w:t></w:r></w:p>')
        parts.append('</w:body></w:document>')
        zf.writestr('word/document.xml', '\n'.join(parts))
    return buf.getvalue()

files = sorted(glob.glob(os.path.join(CHAPTERS, 'ch*.nwd')))
ok = 0
for f in files:
    n = int(re.search(r'ch(\d+)\.nwd', os.path.basename(f)).group(1))
    title, body = parse_nwd(f)
    data = build_docx(title, body)
    out = os.path.join(DRAFTS, f'ch{n:03d}.docx')
    with open(out, 'wb') as wf:
        wf.write(data)
    ok += 1
    print(f'ch{n:03d} -> {out} ({len(data)//1024}KB)')

print(f'\n完成: {ok} 章已生成到 {DRAFTS}')

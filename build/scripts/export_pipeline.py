#!/usr/bin/env python3
"""
导出管线 — 将章节导出为多种格式 (TXT/DOCX/HTML/EPUB)

用法:
    python export_pipeline.py <format> [options]

格式:
    txt       纯文本 (番茄小说/七猫格式)
    docx      Word 文档 (起点投稿格式)
    html      HTML 单页 (所有章节合辑)
    epub      EPUB 电子书
    all       导出全部格式

选项:
    --chapters START-END   指定章节范围 (默认: 全部)
    --volume N             只导出第 N 卷
    --platform PLATFORM    平台适配 (fanqiao/qidian/qimao)
    --output DIR           输出目录 (默认: build/output/exports/)
    --single               每章单独输出文件
    --stats                导出后显示统计信息
"""

import argparse
import json
import os
import sys
import re
import zipfile
import io
import tempfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from nwd_utils import iter_chapter_files, parse_chapter_range
SCRIPT_ROOT = Path(__file__).resolve().parent
if str(SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPT_ROOT))
from project_context import resolve_context

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONTEXT = resolve_context()
BASE_DIR = str(CONTEXT.project_root / "build") if CONTEXT.layout == "legacy-root" else str(CONTEXT.project_root)
PROJECT_DIR = str(CONTEXT.project_root)

# Paths
CHAPTERS_DIR = str(CONTEXT.chapters_dir)
VOLUME_FILE = str(CONTEXT.volume_file)
CHARACTERS_FILE = str(CONTEXT.characters_file)
WORLD_FILE = str(CONTEXT.world_file)
SETTINGS_FILE = str(CONTEXT.settings_file)
TEMPLATE_FILE = str(CONTEXT.templates_dir / "chapter.html")

# Output dirs
EXPORT_DIR = str(CONTEXT.exports_dir)
STATS_DIR = str(CONTEXT.stats_dir)


def configure_context(project_id=None, project_root=None):
    global CONTEXT, BASE_DIR, PROJECT_DIR, CHAPTERS_DIR, VOLUME_FILE
    global CHARACTERS_FILE, WORLD_FILE, SETTINGS_FILE, TEMPLATE_FILE, EXPORT_DIR, STATS_DIR
    CONTEXT = resolve_context(project_id, project_root=project_root)
    BASE_DIR = str(CONTEXT.project_root / "build") if CONTEXT.layout == "legacy-root" else str(CONTEXT.project_root)
    PROJECT_DIR = str(CONTEXT.project_root)
    CHAPTERS_DIR = str(CONTEXT.chapters_dir)
    VOLUME_FILE = str(CONTEXT.volume_file)
    CHARACTERS_FILE = str(CONTEXT.characters_file)
    WORLD_FILE = str(CONTEXT.world_file)
    SETTINGS_FILE = str(CONTEXT.settings_file)
    TEMPLATE_FILE = str(CONTEXT.templates_dir / "chapter.html")
    EXPORT_DIR = str(CONTEXT.exports_dir)
    STATS_DIR = str(CONTEXT.stats_dir)


def project_metadata():
    return {
        "project_id": CONTEXT.project_id,
        "title": CONTEXT.title,
        "genre": CONTEXT.genre,
        "theme": CONTEXT.profile.get("theme", ""),
        "style_profile": CONTEXT.style_profile,
    }


def load_json(path):
    if not os.path.exists(path):
        return {}
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    if os.path.abspath(str(path)) == os.path.abspath(SETTINGS_FILE):
        settings = data.setdefault('settings', {})
        settings['project'] = CONTEXT.title
    return data


def load_chapter_nwd(filepath):
    """解析 .nwd 文件，提取元数据和正文"""
    meta = {}
    current_section = None
    section_buffer = []

    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    for idx, line in enumerate(lines):
        line = line.rstrip('\n')
        stripped = line.strip()
        
        # 检查是否是 section 头 [SectionName]
        if re.match(r'^\[(\w+)\]$', stripped):
            # 保存上一个 section
            if current_section and section_buffer:
                meta[current_section] = '\n'.join(section_buffer)
            
            # 特殊处理: 第一个 section 如果是 [Title]，之前的非空行才是 title_raw
            if current_section is None and stripped == '[Title]':
                # 没有 title_raw，标题在 Title section 的第一行
                current_section = stripped[1:-1]
                section_buffer = []
                continue
            
            current_section = stripped[1:-1]
            section_buffer = []
            continue
        
        # 第一个 section 之前的非空行是标题
        if current_section is None and stripped:
            meta['title_raw'] = stripped
            continue
            
        if current_section:
            section_buffer.append(line)

    # 保存最后一个 section
    if current_section and section_buffer:
        meta[current_section] = '\n'.join(section_buffer)

    # 解析章节号 — 优先从 [ChapterMeta] 中读取
    chapter_meta_text = meta.get('ChapterMeta', '')
    ch_match = re.search(r'chapter_number:(\d+)', chapter_meta_text)
    if ch_match:
        meta['chapter_number'] = int(ch_match.group(1))
    else:
        # 其次从标题行解析
        title_raw = meta.get('title_raw', '')
        ch_match = re.search(r'第(\d+)章', title_raw)
        meta['chapter_number'] = int(ch_match.group(1)) if ch_match else 0

    # 标题 — 优先从 title_raw（[Title] 之前的行），否则从 Title section 取第一行
    if meta.get('title_raw'):
        meta['title'] = meta['title_raw']
    elif 'Title' in meta and meta['Title'].strip():
        meta['title'] = meta['Title'].strip().split('\n')[0]
    else:
        meta['title'] = f"第{meta.get('chapter_number', '?')}章"

    return meta


def get_available_chapters(chapters_range=None):
    """获取所有章节文件"""
    if not os.path.exists(CHAPTERS_DIR):
        return []
    chapters = []
    selected = parse_chapter_range(chapters_range)
    for fpath in iter_chapter_files(CHAPTERS_DIR, selected):
        meta = load_chapter_nwd(fpath)
        chapters.append({
            'filename': fpath.name,
            'path': str(fpath),
            'meta': meta
        })
    return chapters


def chapter_key(chapter):
    """Return a unique export key, preserving a/b episode suffixes."""
    filename = chapter.get('filename', '')
    stem = Path(filename).stem
    if re.fullmatch(r'ch\d+[ab]?', stem, re.IGNORECASE):
        return stem.lower()
    return f"ch{chapter.get('meta', {}).get('chapter_number', 0):03d}"


def logical_chapter_count(chapters):
    return len({chapter.get('meta', {}).get('chapter_number', 0) for chapter in chapters})


def parse_nwd_body(meta):
    """从 nwd 元数据中提取正文内容（实际写作后这里是 AI 填充的正文）"""
    # 当前 nwd 格式中，正文尚未填充。
    # 这里返回一个占位符，实际使用时会替换为 AI 生成的正文
    chapter_num = meta.get('chapter_number', 0)
    title = meta.get('title', f'第{chapter_num}章')
    
    # 正文 — 尝试多个来源
    body = ''
    for key in ['Body', 'Content', 'body', 'content']:
        if key in meta and meta[key].strip():
            body = meta[key]
            break
    
    # 如果没找到标准 body section，尝试从 Notes section 之后的内容提取
    if not body and 'Notes' in meta:
        notes = meta['Notes']
        # Notes 后面的文本可能是正文
        lines = notes.split('\n')
        for line in lines:
            if line.strip() and not line.strip().startswith('卷纲') and not line.strip().startswith('本卷'):
                body = '\n'.join(l for l in lines if l.strip())
                break
    
    # 如果还是没有，尝试从 Title section 之后找
    if not body and 'Title' in meta:
        title_content = meta['Title']
        # 跳过标题行，取后面的内容
        lines = title_content.strip().split('\n')
        if len(lines) > 1:
            body = '\n'.join(lines[1:])
    
    return body


def export_txt(chapters, platform='fanqiao', output_dir=None, single=False):
    """导出为纯文本格式"""
    if output_dir is None:
        output_dir = os.path.join(EXPORT_DIR, 'txt')
    os.makedirs(output_dir, exist_ok=True)

    # 平台适配参数
    platform_configs = {
        'fanqiao': {
            'name': '番茄小说',
            'chapter_format': '第{num}章 {title}',
            'indent': 2,
            'spacing': 1,
            'author_note': True,
            'word_target': '2000-3000'
        },
        'qidian': {
            'name': '起点中文网',
            'chapter_format': '第{num}章 {title}',
            'indent': 2,
            'spacing': 1,
            'author_note': True,
            'word_target': '3000-4000'
        },
        'qimao': {
            'name': '七猫小说',
            'chapter_format': '第{num}章 {title}',
            'indent': 2,
            'spacing': 0,
            'author_note': False,
            'word_target': '1500-2500'
        }
    }

    config = platform_configs.get(platform, platform_configs['fanqiao'])
    project_meta = load_json(SETTINGS_FILE).get('settings', {})
    project_name = project_meta.get('project', '未命名小说')
    author = '作者'  # 可从项目设置中获取

    total_words = 0
    total_chapters = logical_chapter_count(chapters)
    total_episodes = len(chapters)

    for i, chap in enumerate(chapters):
        meta = chap['meta']
        chapter_num = meta.get('chapter_number', i + 1)
        title = meta.get('title', f'第{chapter_num}章')
        body = parse_nwd_body(meta)

        # 如果正文为空，生成占位符
        if not body:
            body = f"（第{chapter_num}章正文待AI生成 — 当前为导出管线测试）\n\n"

        formatted_title = config['chapter_format'].format(num=chapter_num, title=title.split(' ', 1)[-1] if ' ' in title else '')

        # 段落缩进
        indent = ' ' * config['indent']
        paragraphs = body.strip().split('\n')
        formatted_lines = [indent + p for p in paragraphs if p.strip()]
        formatted_text = '\n\n'.join(formatted_lines)

        if single:
            # 每章单独文件
            out_path = os.path.join(output_dir, f'{chapter_key(chap)}_{formatted_title}.txt')
            with open(out_path, 'w', encoding='utf-8') as f:
                f.write(f"{formatted_title}\n\n{formatted_text}\n")
            print(f"  [OK] {out_path}")
        else:
            # 合并为一个文件
            pass  # handled below

        total_words += len(body)

    # 合并输出
    if not single:
        out_path = os.path.join(output_dir, f'{project_name}_全文.txt')
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(f"《{project_name}》\n")
            f.write(f"作者: {author}\n")
            f.write(f"平台适配: {config['name']}\n")
            f.write(f"导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"逻辑章节数: {total_chapters}\n")
            f.write(f"分集文件数: {total_episodes}\n")
            f.write(f"总字数: {total_words}\n")
            f.write("=" * 60 + "\n\n")

            for chap in chapters:
                meta = chap['meta']
                chapter_num = meta.get('chapter_number', 0)
                title = meta.get('title', '')
                body = parse_nwd_body(meta) or "（正文待填充）"
                
                formatted_title = config['chapter_format'].format(
                    num=chapter_num, 
                    title=title.split(' ', 1)[-1] if ' ' in title else str(chapter_num)
                )
                
                f.write(f"\n{formatted_title}\n\n")
                indent = ' ' * config['indent']
                for line in body.strip().split('\n'):
                    f.write(indent + line + '\n')
                f.write('\n' + '-' * 40 + '\n')

        print(f"  [OK] 合辑: {out_path}")

    return total_words, total_chapters


def export_docx(chapters, platform='qidian', output_dir=None):
    """
    导出为 DOCX 格式
    
    使用 zipfile 手动构建 DOCX（不需要 python-docx 依赖）
    DOCX 本质是一个 ZIP 包，包含特定的 XML 文件
    """
    if output_dir is None:
        output_dir = os.path.join(EXPORT_DIR, 'docx')
    os.makedirs(output_dir, exist_ok=True)

    project_meta = load_json(SETTINGS_FILE).get('settings', {})
    project_name = project_meta.get('project', '未命名小说').replace(' — ', '-')
    author = '作者'

    out_path = os.path.join(output_dir, f'{project_name}.docx')

    # 构建 DOCX ZIP
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        # [Content_Types].xml
        zf.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>''')

        # _rels/.rels
        zf.writestr('_rels/.rels', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>''')

        # word/_rels/document.xml.rels
        zf.writestr('word/_rels/document.xml.rels', '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
</Relationships>''')

        # word/document.xml — 构建文档内容
        doc_parts = []
        doc_parts.append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>')
        doc_parts.append('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                         'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                         'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                         '<w:body>')

        for chap in chapters:
            meta = chap['meta']
            chapter_num = meta.get('chapter_number', 0)
            title = meta.get('title', f'第{chapter_num}章')
            body = parse_nwd_body(meta) or "（正文待填充）"

            # 章节标题
            title_text = title.replace('第{}章 '.format(chapter_num), f'第{chapter_num}章 ')
            doc_parts.append('<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
                           f'<w:r><w:t xml:space="preserve">{title_text}</w:t></w:r>'
                           '</w:p>')
            doc_parts.append('<w:p><w:br/></w:p>')

            # 正文段落
            for line in body.strip().split('\n'):
                line = line.strip()
                if line:
                    doc_parts.append(f'<w:p><w:r><w:t xml:space="preserve">    {line}</w:t></w:r></w:p>')

            # 分隔线
            doc_parts.append('<w:p><w:br/></w:p>')

        doc_parts.append('</w:body></w:document>')

        zf.writestr('word/document.xml', '\n'.join(doc_parts))

    # 写入文件
    with open(out_path, 'wb') as f:
        f.write(buf.getvalue())

    print(f"  [OK] {out_path} ({os.path.getsize(out_path)} bytes)")
    return out_path


def _build_docx_bytes(chapters):
    """Build a minimal valid DOCX package for the supplied chapter list."""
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

        doc_parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<w:body>'
        ]

        for chap in chapters:
            meta = chap['meta']
            title = meta.get('title', f"第{meta.get('chapter_number', 0)}章")
            body = parse_nwd_body(meta) or "（正文待填充）"
            doc_parts.append(
                '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
                f'<w:r><w:t xml:space="preserve">{xml_escape(title)}</w:t></w:r>'
                '</w:p>'
            )
            doc_parts.append('<w:p><w:br/></w:p>')

            for line in body.strip().splitlines():
                line = line.strip()
                if line:
                    doc_parts.append(
                        '<w:p><w:r><w:t xml:space="preserve">'
                        f'    {xml_escape(line)}'
                        '</w:t></w:r></w:p>'
                    )
            doc_parts.append('<w:p><w:br/></w:p>')

        doc_parts.append('</w:body></w:document>')
        zf.writestr('word/document.xml', '\n'.join(doc_parts))
    return buf.getvalue()


def export_docx_chapters(chapters, output_dir=None):
    """Export each chapter or split episode as an individual DOCX file."""
    if output_dir is None:
        output_dir = os.path.join(EXPORT_DIR, 'docx')
    os.makedirs(output_dir, exist_ok=True)

    output_paths = []
    for chap in chapters:
        key = chapter_key(chap)
        out_path = Path(output_dir) / f'{key}.docx'
        payload = _build_docx_bytes([chap])
        fd, temp_name = tempfile.mkstemp(
            prefix=f'.{out_path.stem}.', suffix='.tmp', dir=str(out_path.parent)
        )
        try:
            with os.fdopen(fd, 'wb') as handle:
                handle.write(payload)
            os.replace(temp_name, out_path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise
        output_paths.append(str(out_path))

    print(f"  [OK] single-chapter DOCX: {len(output_paths)} files -> {output_dir}")
    return output_paths


def export_html(chapters, platform='fanqiao', output_dir=None, single=False):
    """导出为 HTML 格式"""
    if output_dir is None:
        output_dir = os.path.join(EXPORT_DIR, 'html')
    os.makedirs(output_dir, exist_ok=True)

    # 加载模板
    template = load_json(SETTINGS_FILE).get('settings', {})
    project_name = template.get('project', '未命名小说').split('—')[0].strip()

    with open(TEMPLATE_FILE, 'r', encoding='utf-8') as f:
        html_template = f.read()

    total_words = 0

    for chap in chapters:
        meta = chap['meta']
        chapter_num = meta.get('chapter_number', 0)
        title = meta.get('title', f'第{chapter_num}章')
        body = parse_nwd_body(meta) or "（正文待填充）"

        # 格式化正文为 HTML
        paragraphs = body.strip().split('\n')
        html_content = ''.join(f'<p>{p}</p>' for p in paragraphs if p.strip())
        total_words += len(body)

        if single:
            # 单章 HTML
            html = html_template.replace('{{CHAPTER_TITLE}}', title)
            html = html.replace('{{CHAPTER_CONTENT}}', html_content)
            html = html.replace('{{PREV_LINK}}', f'上一章: {"第%d章" % (chapter_num-1) if chapter_num > 1 else "无"}')
            html = html.replace('{{NEXT_LINK}}', f'下一章: {"第%d章" % (chapter_num+1) if chapter_num < len(chapters) else "无"}')
            
            out_path = os.path.join(output_dir, f'{chapter_key(chap)}.html')
            with open(out_path, 'w', encoding='utf-8') as f:
                f.write(html)
            print(f"  [OK] {out_path}")
        else:
            # 合辑 HTML
            pass

    # 合辑
    if not single:
        all_content = ''
        for chap in chapters:
            meta = chap['meta']
            chapter_num = meta.get('chapter_number', 0)
            title = meta.get('title', f'第{chapter_num}章')
            body = parse_nwd_body(meta) or "（正文待填充）"
            paragraphs = body.strip().split('\n')
            para_html = ''.join(f'<p>{p}</p>' for p in paragraphs if p.strip())
            all_content += f'<h1 class="chapter-title">{title}</h1>\n{para_html}\n<hr style="margin:30px 0;border:none;border-top:1px solid #ddd;">\n'

        nav_links = ''
        for chap in chapters:
            meta = chap['meta']
            cn = meta.get('chapter_number', 0)
            tl = meta.get('title', '')
            nav_links += f'<a href="{chapter_key(chap)}.html">{tl}</a> | '

        html = html_template.replace('{{CHAPTER_TITLE}}', f'《{project_name}》目录')
        html = html.replace('{{CHAPTER_CONTENT}}', all_content)
        html = html.replace('{{PREV_LINK}}', nav_links)
        html = html.replace('{{NEXT_LINK}}', f'总字数: {total_words}')

        out_path = os.path.join(output_dir, 'index.html')
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(html)
        print(f"  [OK] 合辑: {out_path}")

    return total_words, logical_chapter_count(chapters)


def export_epub(chapters, output_dir=None):
    """导出为 EPUB 格式 (简化版)"""
    if output_dir is None:
        output_dir = os.path.join(EXPORT_DIR, 'epub')
    os.makedirs(output_dir, exist_ok=True)

    project_meta = load_json(SETTINGS_FILE).get('settings', {})
    project_name = project_meta.get('project', '未命名小说').split('—')[0].strip()

    out_path = os.path.join(output_dir, f'{project_name}.epub')

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        # mimetype (must be first, uncompressed)
        zf.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)

        # META-INF/container.xml
        zf.writestr('META-INF/container.xml', '''<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>''')

        # OEBPS/content.opf
        chapter_items = ''
        spine_items = ''
        for i, chap in enumerate(chapters):
            meta = chap['meta']
            cn = meta.get('chapter_number', i + 1)
            tl = meta.get('title', f'第{cn}章')
            key = chapter_key(chap)
            chapter_items += f'    <item id="{key}" href="{key}.xhtml" media-type="application/xhtml+xml"/>\n'
            spine_items += f'    <itemref idref="{key}"/>\n'

        opf_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid" version="3.0">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>{project_name}</dc:title>
    <dc:language>zh-CN</dc:language>
    <dc:identifier id="uid">urn:uuid:{datetime.now().strftime("%Y%m%d%H%M%S")}</dc:identifier>
    <dc:creator>作者</dc:creator>
    <meta property="dcterms:modified">{datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>
  </metadata>
  <manifest>
{chapter_items}    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    <item id="style" href="style.css" media-type="text/css"/>
  </manifest>
  <spine toc="nav">
{spine_items}  </spine>
</package>'''
        zf.writestr('OEBPS/content.opf', opf_content)

        # OEBPS/style.css
        zf.writestr('OEBPS/style.css', '''@page { margin: 1em; }
body { font-family: "PingFang SC", "Microsoft YaHei", serif; line-height: 1.8; }
h2 { text-align: center; margin-top: 2em; }
p { text-indent: 2em; margin: 0.5em 0; }''')

        # OEBPS/nav.xhtml
        nav_chapters = ''
        for chap in chapters:
            meta = chap['meta']
            cn = meta.get('chapter_number', 0)
            tl = meta.get('title', '')
            key = chapter_key(chap)
            nav_chapters += f'      <li><a href="{key}.xhtml">{tl}</a></li>\n'

        zf.writestr('OEBPS/nav.xhtml', f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>目录</title></head>
<body>
  <nav epub:type="toc">
    <h1>目录</h1>
    <ol>
{nav_chapters}    </ol>
  </nav>
</body>
</html>''')

        # Chapter files
        for chap in chapters:
            meta = chap['meta']
            cn = meta.get('chapter_number', 0)
            title = meta.get('title', f'第{cn}章')
            body = parse_nwd_body(meta) or "（正文待填充）"
            paras = ''.join(f'<p>{p}</p>' for p in body.strip().split('\n') if p.strip())
            key = chapter_key(chap)
            
            zf.writestr(f'OEBPS/{key}.xhtml', f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>{title}</title></head>
<body>
  <h2>{title}</h2>
  {paras}
</body>
</html>''')

    with open(out_path, 'wb') as f:
        f.write(buf.getvalue())

    print(f"  [OK] {out_path} ({os.path.getsize(out_path) / 1024:.1f} KB)")
    return out_path


def generate_stats(chapters, output_dir=None):
    """生成统计报告"""
    if output_dir is None:
        output_dir = STATS_DIR
    os.makedirs(output_dir, exist_ok=True)

    total_words = 0
    total_chapters = logical_chapter_count(chapters)
    total_episodes = len(chapters)
    volumes = {}

    for chap in chapters:
        meta = chap['meta']
        cn = meta.get('chapter_number', 0)
        body = parse_nwd_body(meta)
        word_count = len(body.replace(' ', '').replace('\n', ''))
        total_words += word_count

        # 从 ChapterMeta section 中提取 volume
        chapter_meta_text = meta.get('ChapterMeta', '')
        vol_match = re.search(r'^volume:(\d+)', chapter_meta_text, re.MULTILINE)
        vol = vol_match.group(1) if vol_match else '?'
        if vol not in volumes:
            volumes[vol] = {'chapters': 0, 'words': 0}
        volumes[vol]['chapters'] += 1
        volumes[vol]['words'] += word_count

    avg_words = total_words // total_chapters if total_chapters > 0 else 0

    report = {
        "generated_at": datetime.now().isoformat(),
        "total_chapters": total_chapters,
        "total_episodes": total_episodes,
        "total_words": total_words,
        "average_words_per_chapter": avg_words,
        "volumes": volumes,
        "status_distribution": {
            "draft": total_chapters,  # 当前都是 draft
            "final": 0
        }
    }

    out_path = os.path.join(output_dir, 'export_stats.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # 也输出人类可读版本
    readable_path = os.path.join(output_dir, 'export_summary.txt')
    with open(readable_path, 'w', encoding='utf-8') as f:
        f.write("=" * 50 + "\n")
        f.write("导出统计报告\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"总章节数: {total_chapters}\n")
        f.write(f"总字数: {total_words}\n")
        f.write(f"平均每章: {avg_words} 字\n\n")
        f.write("各卷统计:\n")
        for vol, data in volumes.items():
            f.write(f"  第{vol}卷: {data['chapters']}章, {data['words']}字\n")

    print(f"  [OK] 统计: {out_path}")
    print(f"  [OK] 摘要: {readable_path}")
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Export .nwd chapters to txt/docx/html/epub."
    )
    parser.add_argument(
        "format",
        nargs="?",
        default="all",
        choices=["txt", "docx", "html", "epub", "stats", "all"],
    )
    parser.add_argument("--chapters", help="Chapter range, for example 21-25 or 1,3,5")
    parser.add_argument("--platform", default="fanqiao", help="fanqiao/qidian/qimao")
    parser.add_argument("--output", help="Override output directory for the selected format")
    parser.add_argument("--single", action="store_true", help="Write one file per chapter when supported")
    parser.add_argument("--stats", action="store_true", help="Generate export stats")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)

    fmt = args.format.lower()
    platform = args.platform
    single = args.single

    # 获取所有章节
    chapters = get_available_chapters(args.chapters)
    if not chapters:
        print("错误: 没有找到章节文件。请先运行 generate_chapter.py 生成章节。")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"导出管线 — {logical_chapter_count(chapters)} 个逻辑章节 / {len(chapters)} 个分集文件")
    print(f"{'='*60}\n")

    for chap in chapters:
        meta = chap['meta']
        print(f"  第{meta.get('chapter_number', '?')}章: {meta.get('title', 'N/A')}")

    print()

    if fmt in ('txt', 'all'):
        print("--- TXT 导出 ---")
        output_dir = args.output if fmt == 'txt' and args.output else None
        words, count = export_txt(chapters, platform=platform, output_dir=output_dir, single=single)
        print(f"  总计: {words} 字, {count} 章\n")

    if fmt in ('docx', 'all'):
        print("--- DOCX 导出 ---")
        output_dir = args.output if fmt == 'docx' and args.output else None
        if single:
            export_docx_chapters(chapters, output_dir=output_dir)
        else:
            export_docx(chapters, platform=platform, output_dir=output_dir)
        print()

    if fmt in ('html', 'all'):
        print("--- HTML 导出 ---")
        output_dir = args.output if fmt == 'html' and args.output else None
        words, count = export_html(chapters, platform=platform, output_dir=output_dir, single=single)
        print(f"  总计: {words} 字, {count} 章\n")

    if fmt in ('epub', 'all'):
        print("--- EPUB 导出 ---")
        output_dir = args.output if fmt == 'epub' and args.output else None
        export_epub(chapters, output_dir=output_dir)
        print()

    if fmt in ('stats', 'all') or args.stats:
        print("--- 统计报告 ---")
        output_dir = args.output if fmt == 'stats' and args.output else None
        generate_stats(chapters, output_dir=output_dir)
        print()

    print(f"{'='*60}")
    print("导出完成")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()

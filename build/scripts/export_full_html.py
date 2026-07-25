#!/usr/bin/env python3
"""
导出全部2000章为单个HTML文件 — 带目录导航
"""
import os
import re
import json
from datetime import datetime

CHAPTERS_DIR = r"D:\AI novel\build\content\chapters"
ARCH_FILE = r"D:\AI novel\build\pages\macro-architecture.json"
OUTPUT_FILE = r"D:\AI novel\build\output\苟在异界长生久视_全2000章.html"

with open(ARCH_FILE, 'r', encoding='utf-8') as f:
    arch = json.load(f)
volumes = arch['volumes']

def load_chapter(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    title_match = re.search(r'\[Title\]\n(.*?)(?=\n\[|\Z)', content, re.DOTALL)
    title = title_match.group(1).strip() if title_match else ""
    
    meta_match = re.search(r'\[ChapterMeta\]\n(.*?)\n\[', content, re.DOTALL)
    chapter_num = 0
    volume = 0
    if meta_match:
        meta_text = meta_match.group(1)
        num_m = re.search(r'chapter_number:(\d+)', meta_text)
        vol_m = re.search(r'volume:(\d+)', meta_text)
        chapter_num = int(num_m.group(1)) if num_m else 0
        volume = int(vol_m.group(1)) if vol_m else 0
    
    body_match = re.search(r'\[Body\]\n(.*)', content, re.DOTALL)
    body = body_match.group(1).strip() if body_match else ""
    
    wc = len(re.findall(r'[\u4e00-\u9fff]', body))
    
    return {
        'title': title,
        'chapter_num': chapter_num,
        'volume': volume,
        'body': body,
        'word_count': wc
    }

def get_vol_title(volume_num):
    for v in volumes:
        if v['vn'] == volume_num:
            return f"Vol.{v['vn']:2d} [{v['title']}] Ch.{v['chs'][0]:4d}-{v['chs'][1]:4d}"
    return f"Vol.{volume_num}"

# 加载所有章节
chapters = []
for fname in sorted(os.listdir(CHAPTERS_DIR)):
    if fname.startswith('ch') and fname.endswith('.nwd'):
        filepath = os.path.join(CHAPTERS_DIR, fname)
        chap = load_chapter(filepath)
        if chap['chapter_num'] > 0:
            chapters.append(chap)

chapters.sort(key=lambda x: x['chapter_num'])
print(f"加载 {len(chapters)} 章")

total_words = sum(c['word_count'] for c in chapters)

vol_ranges = {}
for c in chapters:
    v = c['volume']
    if v not in vol_ranges:
        vol_ranges[v] = []
    vol_ranges[v].append(c['chapter_num'])

now_str = datetime.now().strftime('%Y-%m-%d %H:%M')

# ========== 构建 HTML ==========
html = []
html.append('<!DOCTYPE html>')
html.append('<html lang="zh-CN">')
html.append('<head>')
html.append('<meta charset="UTF-8">')
html.append('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
html.append('<title>苟在异界长生久视 - 全2000章</title>')
html.append('<style>')
html.append('* { margin: 0; padding: 0; box-sizing: border-box; }')
html.append('body { font-family: "PingFang SC","Microsoft YaHei","Noto Sans SC",sans-serif; line-height:2; color:#333; background:#fafafa; }')
html.append('.container { max-width:800px; margin:0 auto; padding:20px; }')
html.append('.cover { text-align:center; padding:80px 20px; background:linear-gradient(135deg,#1a1a2e,#16213e,#0f3460); color:#fff; margin-bottom:40px; border-radius:8px; }')
html.append('.cover h1 { font-size:2.5em; margin-bottom:20px; letter-spacing:4px; }')
html.append('.cover .subtitle { font-size:1.2em; color:#aaa; margin-bottom:10px; }')
html.append('.cover .stats { font-size:0.95em; color:#888; margin-top:30px; }')
html.append('.cover .stats span { display:inline-block; margin:0 15px; }')
html.append('.toc { background:#fff; padding:30px; margin-bottom:40px; border-radius:8px; box-shadow:0 2px 8px rgba(0,0,0,0.06); }')
html.append('.toc h2 { font-size:1.5em; margin-bottom:20px; padding-bottom:10px; border-bottom:2px solid #0f3460; color:#0f3460; }')
html.append('.toc-search { width:100%; padding:10px 15px; font-size:1em; border:1px solid #ddd; border-radius:4px; margin-bottom:20px; outline:none; }')
html.append('.toc-search:focus { border-color:#0f3460; }')
html.append('.volume-section { margin-bottom:20px; }')
html.append('.volume-header { font-size:1.1em; font-weight:bold; color:#0f3460; padding:8px 0; cursor:pointer; user-select:none; border-bottom:1px solid #eee; }')
html.append('.volume-header:hover { color:#e94560; }')
html.append('.chapter-links { display:flex; flex-wrap:wrap; gap:8px; padding:10px 0 10px 20px; }')
html.append('.chapter-links a { display:inline-block; padding:3px 10px; font-size:0.85em; color:#555; text-decoration:none; background:#f5f5f5; border-radius:3px; transition:all 0.2s; }')
html.append('.chapter-links a:hover { background:#0f3460; color:#fff; }')
html.append('.chapter { background:#fff; padding:40px 30px; margin-bottom:30px; border-radius:8px; box-shadow:0 2px 8px rgba(0,0,0,0.06); }')
html.append('.chapter-header { text-align:center; margin-bottom:30px; padding-bottom:15px; border-bottom:1px solid #eee; }')
html.append('.chapter-header h2 { font-size:1.6em; color:#1a1a2e; margin-bottom:8px; }')
html.append('.chapter-header .meta { font-size:0.85em; color:#999; }')
html.append('.chapter-body p { text-indent:2em; margin-bottom:12px; text-align:justify; }')
html.append('.chapter-nav { display:flex; justify-content:space-between; margin-top:30px; padding-top:15px; border-top:1px solid #eee; }')
html.append('.chapter-nav a { color:#0f3460; text-decoration:none; font-size:0.9em; padding:5px 15px; border:1px solid #ddd; border-radius:4px; transition:all 0.2s; }')
html.append('.chapter-nav a:hover { background:#0f3460; color:#fff; border-color:#0f3460; }')
html.append('.back-top { position:fixed; bottom:30px; right:30px; width:44px; height:44px; background:#0f3460; color:#fff; border-radius:50%; display:flex; align-items:center; justify-content:center; text-decoration:none; font-size:1.2em; opacity:0.8; transition:opacity 0.2s; }')
html.append('.back-top:hover { opacity:1; }')
html.append('.vol-content { display:block; }')
html.append('</style>')
html.append('</head>')
html.append('<body>')

# 封面
html.append('<div class="container">')
html.append('<div class="cover">')
html.append('<h1>苟在异界长生久视</h1>')
html.append('<div class="subtitle">作者: AI Novel Generator</div>')
html.append('<div class="subtitle">苟道流 · 长生流 · 玄幻修仙</div>')
html.append('<div class="stats">')
html.append(f'<span>总章节: {len(chapters)} 章</span>')
html.append(f'<span>总字数: {total_words:,} 字</span>')
html.append(f'<span>导出时间: {now_str}</span>')
html.append('</div></div>')

# 目录
html.append('<div class="toc"><h2>目录</h2>')
html.append('<input type="text" class="toc-search" id="tocSearch" placeholder="搜索章节号..." onkeyup="filterTOC()">')

for v in sorted(vol_ranges.keys()):
    ch_nums = vol_ranges[v]
    vol_info = get_vol_title(v)
    html.append(f'<div class="volume-section" data-vol="{v}">')
    html.append(f'<div class="volume-header" onclick="toggleVol(this)">{vol_info}</div>')
    html.append('<div class="chapter-links vol-content">')
    for cn in ch_nums:
        html.append(f'<a href="#ch{cn:04d}">{cn}</a>')
    html.append('</div></div>')

html.append('</div>')

# 章节
for chap in chapters:
    cn = chap['chapter_num']
    vol = chap['volume']
    wc = chap['word_count']
    html.append(f'<div class="chapter" id="ch{cn:04d}">')
    html.append(f'<div class="chapter-header">')
    html.append(f'<h2>{chap["title"]}</h2>')
    html.append(f'<div class="meta">第{cn}章 · {get_vol_title(vol)} · {wc}字</div>')
    html.append('</div>')
    
    for line in chap['body'].split('\n'):
        line = line.strip()
        if line:
            # 转义HTML特殊字符
            escaped = line.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
            html.append(f'<p>{escaped}</p>')
    
    prev_link = f'<a href="#ch{cn-1:04d}">&larr; 第{cn-1}章</a>' if cn > 1 else '<span></span>'
    next_link = f'<a href="#ch{cn+1:04d}">第{cn+1}章 &rarr;</a>' if cn < len(chapters) else '<span></span>'
    html.append(f'<div class="chapter-nav">{prev_link}{next_link}</div>')
    html.append('</div>')

# 回到顶部
html.append('<a href="#" class="back-top" title="回到顶部">↑</a>')

# JS
html.append('<script>')
html.append('function toggleVol(el){var c=el.nextElementSibling;c.style.display=c.style.display==="none"?"block":"none";}')
html.append('function filterTOC(){var i=document.getElementById("tocSearch").value.toLowerCase();document.querySelectorAll(".chapter-links a").forEach(function(a){var n=a.textContent.trim();a.style.display=(!i||n.includes(i))?"inline-block":"none";});}')
html.append('document.querySelectorAll("a[href^=\\"#\\"]").forEach(function(a){a.addEventListener("click",function(e){e.preventDefault();var t=document.querySelector(this.getAttribute("href"));if(t)t.scrollIntoView({behavior:"smooth",block:"start"});});});')
html.append('</script>')

html.append('<div style="text-align:center;padding:40px;color:#999;font-size:0.85em;">')
html.append('--- 苟在异界长生久视 · 全2000章 ---')
html.append(f'<br>导出时间: {now_str}')
html.append('</div>')
html.append('</div>')
html.append('</body>')
html.append('</html>')

# 写入
output = '\n'.join(html)
os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write(output)

size = os.path.getsize(OUTPUT_FILE)
print(f'\n{"="*60}')
print(f'HTML导出完成')
print(f'  文件: {OUTPUT_FILE}')
print(f'  大小: {size:,} bytes ({size//1024} KB)')
print(f'  章节: {len(chapters)} 章')
print(f'  总字数: {total_words:,} 字')
print(f'  平均: {total_words//len(chapters)} 字/章')
print(f'{"="*60}')

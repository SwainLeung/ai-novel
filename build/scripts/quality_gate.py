#!/usr/bin/env python3
"""
质量门禁 — 章节生成后的自动验证管线

用途: 在AI生成章节正文后，自动检查字数、逻辑一致性、格式合规性
如果任何检查失败，报告具体问题，不通过则不允许导出。

用法:
    python quality_gate.py              # 检查所有章节
    python quality_gate.py --chapters 1-5  # 只检查1-5章
    python quality_gate.py --fix          # 自动标记不足的章节
    python quality_gate.py --report       # 生成详细报告
"""

import json
import os
import re
import sys
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
CHAPTERS_DIR = os.path.join(BASE_DIR, "content", "chapters")
VOLUME_FILE = os.path.join(BASE_DIR, "pages", "volume-outline.json")
CHARACTERS_FILE = os.path.join(BASE_DIR, "dict", "characters.json")

# ==================== 质量标准 ====================
STANDARDS = {
    "min_words_per_chapter": 2000,   # 每章最少字数(含标点)
    "max_words_per_chapter": 5000,   # 每章最多字数
    "target_words_per_chapter": 2500, # 目标字数
    "required_sections": ["Title", "ChapterMeta", "Body"],
    "title_pattern": r"第[一二三四五六七八九十百千万\d]+章\s*.+",
    "word_count_in_meta": True,       # ChapterMeta中必须有word_count_target
    "tension_target_in_meta": True,   # ChapterMeta中必须有tension_target
    "allowed_statuses": ["draft", "review", "final"],
}


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def parse_nwd(filepath):
    """解析.nwd文件，提取各section内容"""
    meta = {}
    current_section = None
    section_buffer = []
    
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    for idx, line in enumerate(lines):
        line = line.rstrip('\n')
        stripped = line.strip()

        if re.match(r'^\[(\w+)\](\s*)$', stripped):
            if current_section and section_buffer:
                meta[current_section] = '\n'.join(section_buffer)
            if current_section is None and stripped == '[Title]':
                current_section = stripped[1:-1]
                section_buffer = []
                continue
            current_section = stripped[1:-1]
            section_buffer = []
            continue

        # 兼容 [Body] 后面紧跟正文的情况（如 [Body]正文...）
        if re.match(r'^\[(\w+)\]\s*\S', stripped):
            # 这是一个section header带inline内容
            sec_name = re.match(r'^\[(\w+)\]', stripped).group(1)
            if current_section and section_buffer:
                meta[current_section] = '\n'.join(section_buffer)
            current_section = sec_name
            # 提取header后面的正文
            inline_content = stripped[len(f'[{sec_name}]'):].strip()
            if inline_content:
                section_buffer = [inline_content]
            else:
                section_buffer = []
            continue
        
        if current_section:
            section_buffer.append(line)
    
    if current_section and section_buffer:
        meta[current_section] = '\n'.join(section_buffer)
    
    # 提取章节号
    chapter_meta_text = meta.get('ChapterMeta', '')
    ch_match = re.search(r'chapter_number:(\d+)', chapter_meta_text)
    meta['chapter_number'] = int(ch_match.group(1)) if ch_match else 0
    
    # 提取标题
    if meta.get('title_raw'):
        meta['title'] = meta['title_raw']
    elif 'Title' in meta and meta['Title'].strip():
        meta['title'] = meta['Title'].strip().split('\n')[0]
    else:
        meta['title'] = f"第{meta.get('chapter_number', '?')}章"
    
    # 提取正文
    meta['body'] = meta.get('Body', '')
    
    return meta


def count_words(text):
    """统计含标点的字数（网文标准）"""
    if not text:
        return 0
    return len(re.findall(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]', text))


def check_structure(meta, filepath):
    """检查.nwd文件结构完整性"""
    issues = []
    fname = os.path.basename(filepath)
    
    # 检查必需section
    for section in STANDARDS["required_sections"]:
        if section not in meta:
            issues.append(f"  ❌ 缺少必需section: [{section}]")
    
    # 检查标题格式
    title = meta.get('title', '')
    if not re.match(STANDARDS["title_pattern"], title):
        issues.append(f"  ⚠️ 标题格式不规范: '{title}'")
    
    # 检查ChapterMeta字段
    chapter_meta = meta.get('ChapterMeta', '')
    if STANDARDS["word_count_in_meta"] and 'word_count_target' not in chapter_meta:
        issues.append(f"  ⚠️ ChapterMeta缺少word_count_target")
    if STANDARDS["tension_target_in_meta"] and 'tension_target' not in chapter_meta:
        issues.append(f"  ⚠️ ChapterMeta缺少tension_target")
    
    # 检查status
    status_match = re.search(r'status:(\w+)', chapter_meta)
    if status_match and status_match.group(1) not in STANDARDS["allowed_statuses"]:
        issues.append(f"  ⚠️ 未知status: '{status_match.group(1)}'")
    
    return issues


def check_word_count(meta):
    """检查字数是否达标"""
    issues = []
    body = meta.get('body', '')
    chars = count_words(body)
    cn = meta.get('chapter_number', '?')
    
    if chars == 0:
        issues.append(f"  ❌ 第{cn}章: 正文为空（未填充）")
    elif chars < STANDARDS["min_words_per_chapter"]:
        issues.append(f"  ❌ 第{cn}章: {chars}字 — 低于最低要求{STANDARDS['min_words_per_chapter']}字")
    elif chars > STANDARDS["max_words_per_chapter"]:
        issues.append(f"  ⚠️ 第{cn}章: {chars}字 — 超过最高要求{STANDARDS['max_words_per_chapter']}字")
    
    return chars, issues


def check_logic_consistency(meta, all_chapters):
    """检查基本逻辑一致性"""
    issues = []
    cn = meta.get('chapter_number', 0)
    body = meta.get('body', '')
    
    # 检查章节顺序
    if cn > 0 and cn <= len(all_chapters):
        # 检查是否有明显的剧情跳跃（简单启发式）
        # 如果本章提到了"突破到XX境"，前一章不应该还在更低的境界
        pass  # 需要更复杂的NLP，暂不做
    
    return issues


def generate_report(results):
    """生成质量门禁报告"""
    print("=" * 60)
    print("质量门禁报告")
    print(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    total = len(results)
    passed = sum(1 for r in results if r['pass'])
    failed = total - passed
    
    print(f"\n检查结果: {passed}/{total} 通过, {failed}/{total} 失败")
    
    if failed > 0:
        print(f"\n{'─' * 60}")
        print("失败详情:")
        print(f"{'─' * 60}")
        for r in results:
            if not r['pass']:
                print(f"\n  📄 {r['filename']} (第{r['chapter_number']}章)")
                for issue in r['issues']:
                    print(f"  {issue}")
                if r['word_count'] > 0:
                    print(f"  字数: {r['word_count']}字 (目标: {STANDARDS['min_words_per_chapter']}-{STANDARDS['max_words_per_chapter']})")
    
    # 总体统计
    all_words = [r['word_count'] for r in results if r['word_count'] > 0]
    if all_words:
        print(f"\n{'─' * 60}")
        print("字数统计:")
        print(f"{'─' * 60}")
        print(f"  总字数: {sum(all_words)}")
        print(f"  平均字数: {sum(all_words)//len(all_words)}")
        print(f"  最短: {min(all_words)}字")
        print(f"  最长: {max(all_words)}字")
    
    print(f"\n{'=' * 60}")
    if failed == 0:
        print("✅ 全部通过 — 可以导出")
    else:
        print(f"❌ {failed}章未通过 — 需要先修复再导出")
    print(f"{'=' * 60}")
    
    return failed == 0


def main():
    if not os.path.exists(CHAPTERS_DIR):
        print(f"错误: 找不到章节目录 {CHAPTERS_DIR}")
        sys.exit(1)
    
    # 解析所有章节
    results = []
    all_metas = []
    
    for fname in sorted(os.listdir(CHAPTERS_DIR)):
        if not fname.endswith('.nwd'):
            continue
        fpath = os.path.join(CHAPTERS_DIR, fname)
        meta = parse_nwd(fpath)
        all_metas.append(meta)
        
        # 结构检查
        struct_issues = check_structure(meta, fpath)
        
        # 字数检查
        wc, word_issues = check_word_count(meta)
        
        # 逻辑检查
        logic_issues = check_logic_consistency(meta, all_metas)
        
        all_issues = struct_issues + word_issues + logic_issues
        passed = len(all_issues) == 0 and wc >= STANDARDS["min_words_per_chapter"]
        
        results.append({
            'filename': fname,
            'chapter_number': meta.get('chapter_number', 0),
            'title': meta.get('title', ''),
            'word_count': wc,
            'issues': all_issues,
            'pass': passed
        })
    
    # 生成报告
    ok = generate_report(results)
    
    # 返回退出码
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

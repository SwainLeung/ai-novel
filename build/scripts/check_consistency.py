#!/usr/bin/env python3
"""
check_consistency.py — 跨章一致性检查器（增强版）

从 canon/ + memory_bank + characters.json 加载权威数据，
检查章节正文的 5 项一致性：
1. 人物出场一致性
2. 能力/境界一致性
3. 时间线一致性
4. 地点一致性
5. 性格/行为一致性

用法:
    python check_consistency.py ch001.nwd          # 检查单章
    python check_consistency.py --all               # 检查全部已有章节
    python check_consistency.py --verbose           # 详细输出
    python check_consistency.py ch001.nwd --fix     # 自动修复一致性（标记）
"""

import json
import os
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent.parent
CHAPTERS_DIR = BASE_DIR / "build" / "content" / "chapters"
MEMORY_BANK = BASE_DIR / "build" / "workspace" / "memory_bank.json"
CHARACTERS_FILE = BASE_DIR / "build" / "dict" / "characters.json"
CANON_DIR = BASE_DIR / "build" / "canon"
ARC_OUTLINE = BASE_DIR / "build" / "pages" / "arc-outline.json"
PLOT_THREADS = BASE_DIR / "build" / "pages" / "plot-threads.json"

# 境界等级映射（从 framing.json 的 power_system 对齐）
LEVEL_ORDER = [
    "淬体", "炼气", "筑基", "金丹", "元婴",
    "化神", "炼虚", "合体", "大乘", "渡劫"
]
LEVEL_MAP = {name: i for i, name in enumerate(LEVEL_ORDER)}


def load_json(path):
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def parse_nwd(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()
    sections = {}
    current_section = None
    buf = []
    for line in text.split('\n'):
        m = re.match(r'^\[(\w+)\]$', line.strip())
        if m:
            if current_section:
                sections[current_section] = '\n'.join(buf).strip()
            current_section = m.group(1)
            buf = []
        elif current_section:
            buf.append(line)
    if current_section:
        sections[current_section] = '\n'.join(buf).strip()
    meta = {}
    if 'ChapterMeta' in sections:
        for line in sections['ChapterMeta'].split('\n'):
            if ':' in line:
                k, v = line.split(':', 1)
                meta[k.strip()] = v.strip()
    return {
        'title': sections.get('Title', '').strip(),
        'meta': meta,
        'body': sections.get('Body', ''),
        'full_text': text,
    }


def get_known_names():
    """从 characters.json 和 memory_bank 获取所有已知角色名"""
    names = set()
    chars = load_json(CHARACTERS_FILE)
    mb = load_json(MEMORY_BANK)

    # 主角
    prot = chars.get('protagonist', {})
    if prot.get('name'):
        names.add(prot['name'])

    # 主要角色
    for group in chars.get('main_characters', {}).values():
        for c in group:
            if c.get('name'):
                names.add(c['name'])

    # memory_bank 中的角色
    for cname in mb.get('characters', {}):
        names.add(cname)

    return names


def get_known_locations():
    """从 canon/locations/ 和 memory_bank 获取已知地点"""
    locs = set()
    # canon
    loc_dir = CANON_DIR / "locations"
    if loc_dir.exists():
        for f in loc_dir.glob('*.json'):
            data = load_json(f)
            if 'locations' in data:
                locs.update(data['locations'].keys())
            elif isinstance(data, dict):
                locs.update(data.keys())
    # memory_bank 中的地点
    mb = load_json(MEMORY_BANK)
    for cinfo in mb.get('characters', {}).values():
        if cinfo.get('current_location'):
            locs.add(cinfo['current_location'])
    return locs


def get_protagonist_state():
    """获取主角当前权威状态"""
    mb = load_json(MEMORY_BANK)
    chars = load_json(CHARACTERS_FILE)
    prot_name = chars.get('protagonist', {}).get('name', '陈长生')
    state = mb.get('characters', {}).get(prot_name, {})
    return prot_name, state


def extract_name_mentions(text, known_names):
    """提取正文中出现的已知角色名"""
    found = {}
    for name in sorted(known_names, key=len, reverse=True):
        cnt = text.count(name)
        if cnt > 0:
            found[name] = cnt
    return found


def extract_realm(body):
    """尝试从正文提取当前境界信息"""
    for pat in [
        re.compile(r'突破[了到]?[至]?\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
        re.compile(r'当前[修为境界]?[：:是为]?\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
        re.compile(r'修为[已][达至到]?\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
    ]:
        m = pat.findall(body)
        if m:
            return m[-1]
    return None


def check_characters(body, known_names):
    """1. 人物出场一致性"""
    issues = []
    mentions = extract_name_mentions(body, known_names)
    if not mentions:
        issues.append({
            "level": "INFO", "category": "no_characters",
            "message": "未检测到任何已知角色出场",
            "suggestion": "检查是否有新角色需要加入 characters.json"
        })
    return issues, mentions


def check_power(body, prot_name, state):
    """2. 能力/境界一致性"""
    issues = []
    current_level = state.get('current_level', '')
    found_realm = extract_realm(body)
    if found_realm:
        for prefix, rank in LEVEL_MAP.items():
            if prefix in found_realm:
                expected_rank = LEVEL_MAP.get(current_level, 0)
                if rank > expected_rank + 1:
                    issues.append({
                        "level": "WARNING", "category": "power_jump",
                        "message": f"正文提到 {found_realm}，但 {prot_name} 当前境界是 {current_level}（跳跃过大）",
                        "suggestion": "检查是否写错了境界，或补充突破过程"
                    })
                elif rank < expected_rank:
                    issues.append({
                        "level": "INFO", "category": "power_drop",
                        "message": f"正文提到 {found_realm}，低于当前 {current_level}（可能是回忆/压制）",
                        "suggestion": "确认是否故意写低境界"
                    })
                break
    return issues


def check_timeline(chapter_num, body, plot_threads):
    """3. 时间线一致性"""
    issues = []
    if not plot_threads or 'threads' not in plot_threads:
        return issues
    for thread in plot_threads['threads']:
        fn = thread.get('first_hint_chapter', 0)
        rv = thread.get('revelation_chapter', 9999)
        cl = thread.get('closure_chapter', 9999)
        # 检查伏笔是否在揭晓前就出现了完整信息
        if fn <= chapter_num <= rv:
            # 基本检查 - 不做严格 NER
            pass
        # 检查已经揭晓的线索是否被后续章节忽略
        if cl < chapter_num and thread.get('status') != 'closed':
            issues.append({
                "level": "WARNING", "category": "unresolved_thread",
                "message": f"线索 '{thread['name']}' 原定于 ch{cl} 闭环，但当前 ch{chapter_num} 仍未标记",
                "suggestion": "确认是否已闭环但未更新 plot-threads.json"
            })
    return issues


def check_locations(body, known_locations):
    """4. 地点一致性"""
    issues = []
    # 简单检测：地名后缀模式
    loc_pattern = re.compile(r'[\u4e00-\u9fff]{2,10}(?:镇|城|宗|门|谷|山|林|洞|宫|殿|阁|楼|塔|府|境|域|海|原|泽|墓|地)')
    found_locs = set(loc_pattern.findall(body))
    unknown = found_locs - known_locations
    # 过滤明显的通用词
    common_words = {"时候", "地方", "那里", "这里", "在哪", "哪里", "下面", "前面", "后面", "上面"}
    unknown = unknown - common_words
    for loc in unknown:
        if len(loc) >= 3:  # 至少3个字才报告
            issues.append({
                "level": "INFO", "category": "unknown_location",
                "message": f"新地点 '{loc}' 出现在本章",
                "suggestion": "如为固定场景，请加入 canon/locations/"
            })
    return issues


def check_behavior(body, prot_name, characters):
    """5. 性格/行为一致性"""
    issues = []
    prot = characters.get('protagonist', {})
    flaws = prot.get('flaw', '')
    personality = prot.get('personality', [])

    # 简单的性格一致性格言检查
    if '谨慎' in str(personality) or '隐忍' in str(personality):
        # 检查是否有过于张扬的行为描述
        risky_patterns = ['当众', '公开', '炫耀', '挑衅', '大声宣布']
        for pat in risky_patterns:
            if pat in body[:500]:  # 只检查开头500字
                idx = body.find(pat)
                context = body[max(0, idx - 20): idx + 30]
                issues.append({
                    "level": "NOTE", "category": "personality_check",
                    "message": f"主角性格偏谨慎隐忍，但本章开头有'{pat}'行为: ...{context}...",
                    "suggestion": "确认是否为故意设计（如伪装/剧情需要）"
                })
                break

    return issues


def generate_report(chapter_num, file_name, all_issues, mentions, stats):
    """生成检查报告"""
    print(f"\n{'='*55}")
    print(f"  一致性检查: {file_name} (ch{chapter_num:03d})")
    print(f"{'='*55}")

    if mentions:
        print(f"\n  出场人物:")
        for name, count in sorted(mentions.items(), key=lambda x: -x[1]):
            print(f"    {name}: {count} 次")
    else:
        print(f"\n  出场人物: (无已知角色)")

    severity_count = {"ERROR": 0, "WARNING": 0, "INFO": 0, "NOTE": 0}
    for issue in all_issues:
        sev = issue.get('level', 'INFO')
        severity_count[sev] = severity_count.get(sev, 0) + 1

    print(f"\n  检查统计:")
    for sev, cnt in severity_count.items():
        if cnt > 0:
            print(f"    {sev}: {cnt} 项")

    if all_issues:
        print(f"\n  详细问题:")
        for issue in all_issues:
            sev = issue['level']
            cat = issue['category']
            msg = issue['message']
            sug = issue.get('suggestion', '')
            print(f"  [{sev}][{cat}] {msg}")
            if sug:
                print(f"    → {sug}")

    info = {
        'chapter': chapter_num,
        'file': file_name,
        'characters_mentioned': list(mentions.keys()),
        'issues': all_issues,
        'severity_summary': severity_count,
        'stats': stats,
    }
    return info


def check_single_chapter(nwd_path, verbose=False):
    """检查单章"""
    path = Path(nwd_path) if Path(nwd_path).exists() else CHAPTERS_DIR / nwd_path
    if not path.exists():
        print(f"✗ 文件不存在: {path}")
        return None

    chapter = parse_nwd(path)
    chapter_num = int(chapter['meta'].get('chapter_number', 0))
    body = chapter['body']

    # 加载权威数据
    known_names = get_known_names()
    known_locations = get_known_locations()
    prot_name, prot_state = get_protagonist_state()
    chars = load_json(CHARACTERS_FILE)
    plot_threads = load_json(PLOT_THREADS)

    # 5 项检查
    char_issues, mentions = check_characters(body, known_names)
    power_issues = check_power(body, prot_name, prot_state)
    timeline_issues = check_timeline(chapter_num, body, plot_threads)
    loc_issues = check_locations(body, known_locations)
    behavior_issues = check_behavior(body, prot_name, chars)

    all_issues = char_issues + power_issues + timeline_issues + loc_issues + behavior_issues

    # 基础统计
    cn_chars = len(re.findall(r'[\u4e00-\u9fff]', body))
    stats = {'cn_word_count': cn_chars}

    return generate_report(chapter_num, path.name, all_issues, mentions, stats)


def check_all():
    """检查全部已有章节"""
    nwd_files = sorted(CHAPTERS_DIR.glob('ch*.nwd'))
    print(f"\n扫描到 {len(nwd_files)} 个章节")
    results = []
    for f in nwd_files:
        r = check_single_chapter(f)
        if r:
            results.append(r)
    # 汇总
    print(f"\n{'='*55}")
    print(f"  汇总: 共检查 {len(results)} 章")
    total_issues = sum(len(r['issues']) for r in results)
    warnings = sum(r['severity_summary'].get('WARNING', 0) for r in results)
    print(f"  总问题: {total_issues} (含 WARNING: {warnings})")
    return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description="跨章一致性检查器")
    parser.add_argument("chapters", nargs='*', help="章节文件")
    parser.add_argument("--all", action="store_true", help="检查全部已有章节")
    parser.add_argument("--verbose", action="store_true", help="详细输出")
    args = parser.parse_args()

    if args.all:
        check_all()
    elif args.chapters:
        for ch in args.chapters:
            check_single_chapter(ch, verbose=args.verbose)
    else:
        # 默认检查最新的一个章节
        nwd_files = sorted(CHAPTERS_DIR.glob('ch*.nwd'))
        if nwd_files:
            check_single_chapter(nwd_files[-1], verbose=args.verbose)
        else:
            parser.print_help()


if __name__ == "__main__":
    main()

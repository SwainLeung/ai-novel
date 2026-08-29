#!/usr/bin/env python3
"""
update_from_chapter.py — 章节写入后自动更新联动管线

解析 .nwd 章节文件，提取人物/能力/物品/地点/关系变化，
自动更新 memory_bank.json / characters.json / plot-threads.json。

用法:
    python update_from_chapter.py ch001.nwd              # 更新单章
    python update_from_chapter.py --all                   # 扫描全部已存在章节
    python update_from_chapter.py ch001.nwd --dry-run     # 预览变更不写入
    python update_from_chapter.py ch001.nwd --diff        # 显示前后 diff
"""

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from copy import deepcopy

from project_context import resolve_context
from meme_continuity import suggest_meme_usage_candidates

sys.stdout.reconfigure(encoding='utf-8')

# ==================== 路径配置 ====================

CONTEXT = resolve_context()
BASE_DIR = CONTEXT.project_root
CHAPTERS_DIR = CONTEXT.chapters_dir
MEMORY_BANK = CONTEXT.memory_bank_file
CHARACTERS_FILE = CONTEXT.characters_file
PLOT_THREADS = CONTEXT.thread_file
ARC_OUTLINE = CONTEXT.arc_file
CANON_DIR = CONTEXT.project_root / "canon"
OUTPUT_STATS = CONTEXT.stats_dir


def configure_context(project_id=None, project_root=None):
    """Rebind all sync inputs/outputs to the selected novel project."""
    global CONTEXT, BASE_DIR, CHAPTERS_DIR, MEMORY_BANK, CHARACTERS_FILE
    global PLOT_THREADS, ARC_OUTLINE, CANON_DIR, OUTPUT_STATS
    CONTEXT = resolve_context(project_id, project_root=project_root)
    os.environ["NOVEL_PROJECT_ID"] = CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(CONTEXT.project_root)
    BASE_DIR = CONTEXT.project_root
    CHAPTERS_DIR = CONTEXT.chapters_dir
    MEMORY_BANK = CONTEXT.memory_bank_file
    CHARACTERS_FILE = CONTEXT.characters_file
    PLOT_THREADS = CONTEXT.thread_file
    ARC_OUTLINE = CONTEXT.arc_file
    CANON_DIR = CONTEXT.project_root / "canon"
    OUTPUT_STATS = CONTEXT.stats_dir

# ==================== 中文模式匹配 ====================

# 境界名称列表（从 framing.json 的 power_system 提取）
REALM_NAMES = ["淬体", "炼气", "筑基", "金丹", "元婴", "化神", "炼虚", "合体", "大乘", "渡劫"]
REALM_SUB = ["一层", "二层", "三层", "四层", "五层", "六层", "七层", "八层", "九层",
             "十层", "十一层", "十二层",
             "初期", "中期", "后期", "圆满", "巅峰",
             "一重", "二重", "三重", "四重", "五重", "六重", "七重", "八重", "九重",
             "初凝", "大成", "出窍",
             "入门", "小成", "圆满",
             "幻象", "空明", "归一",
             "分神", "合一", "不灭",
             "小乘", "大乘"]
ALL_REALMS = [f"{r}{s}" for r in REALM_NAMES for s in REALM_SUB]

# 突破模式
BREAKTHROUGH_PATTERNS = [
    re.compile(r'突破[了到]?[至]?\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
    re.compile(r'进入\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
    re.compile(r'达到\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
    re.compile(r'踏入\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
    re.compile(r'晋升[为到]?\s*([\u4e00-\u9fff]+(?:层|期|重|阶|境))'),
]

# 获得物品模式
ITEM_GAIN = re.compile(r'(获得|捡到|得到|拿到|收取|缴获|夺取|买到|换来)[了了]?\s*([\u4e00-\u9fff]{2,10})')
ITEM_LOSS = re.compile(r'(失去|丢失|用掉|消耗|交出|损坏)[了了]?\s*([\u4e00-\u9fff]{2,10})')

# 地点变化
LOCATION_PATTERNS = [
    re.compile(r'(来到|抵达|到达|进入|踏入)\s*([\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]{2,15}(?:镇|城|宗|门|谷|山|林|洞|宫|殿|阁|楼|塔|府|境|域|海|原|泽|墓|地))'),
    re.compile(r'(离开|走出|告别|撤离)\s*([\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]{2,15}(?:镇|城|宗|门|谷|山|林|洞|宫|殿|阁|楼|塔|府|境|域|海|原|泽|墓|地))'),
]

# 寿元点模式
LIFESPAN_PATTERN = re.compile(r'寿元点[+\-]?[=:：]?\s*(\d+)')
ACCUMULATED_PATTERN = re.compile(r'累计[了]?[寿元]?点[：:]\s*(\d+)')

# 情绪/状态变化（用于 arc_matrix）
EMOTION_WORDS = {
    "迷茫": "迷茫", "恐惧": "恐惧", "紧张": "紧张", "警惕": "警惕",
    "平静": "平静", "安心": "安心", "希望": "希望", "坚定": "坚定",
    "愤怒": "愤怒", "不甘": "不甘", "绝望": "绝望", "超然": "超然",
    "好奇": "好奇", "自信": "自信", "掌控": "掌控", "孤独": "孤独",
    "怀疑": "怀疑", "释然": "释然",
}


# ==================== 核心函数 ====================


def parse_nwd(filepath):
    """解析 .nwd 文件为结构化 dict"""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    sections = {}
    current_section = None
    current_content = []

    for line in text.split('\n'):
        stripped = line.strip()
        m = re.match(r'^\[(\w+)\]$', stripped)
        if m:
            if current_section:
                sections[current_section] = '\n'.join(current_content).strip()
            current_section = m.group(1)
            current_content = []
        elif current_section:
            current_content.append(line)

    if current_section:
        sections[current_section] = '\n'.join(current_content).strip()

    # 解析 ChapterMeta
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


def load_json(path):
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def extract_character_mentions(body, known_chars):
    """从正文中提取已知角色的出场"""
    mentions = {}
    for name in known_chars:
        count = body.count(name)
        if count > 0:
            mentions[name] = count
    return mentions


def extract_breakthroughs(body):
    """提取突破信息"""
    results = []
    for pat in BREAKTHROUGH_PATTERNS:
        matches = pat.findall(body)
        results.extend(matches)
    # 过滤有效境界
    valid = [r for r in results if any(realm in r for realm in REALM_NAMES)]
    return valid


def extract_items(body):
    """提取物品变化"""
    gained = ITEM_GAIN.findall(body)
    lost = ITEM_LOSS.findall(body)
    return [g[1] for g in gained], [l[1] for l in lost]


def extract_locations(body):
    """提取地点变化"""
    arrived = []
    left = []
    for pat in LOCATION_PATTERNS:
        matches = pat.findall(body)
        if pat.pattern.startswith('(来到|抵达|到达|进入|踏入)'):
            arrived.extend([m[1] for m in matches])
        else:
            left.extend([m[1] for m in matches])
    return arrived, left


def extract_lifespan(body):
    """提取寿元点变化"""
    points = LIFESPAN_PATTERN.findall(body)
    accumulated = ACCUMULATED_PATTERN.findall(body)
    return points, accumulated


def extract_emotion(body, protagonist_name):
    """尝试推断主角情绪"""
    # 查找包含主角名的段落中的情绪词
    paras = body.split('\n\n')
    for para in paras:
        if protagonist_name in para:
            for word in EMOTION_WORDS:
                if word in para:
                    return EMOTION_WORDS[word]
    return None


def update_memory_bank(chapter_num, body, meta, memory_bank, characters):
    """更新 memory_bank.json"""
    protagonist = memory_bank.get('characters', {}).get('陈长生', {})
    known_names = list(memory_bank.get('characters', {}).keys())
    # 如果还没有角色，从 characters.json 读取
    if not known_names:
        known_names = list(characters.get('main_characters', {}).get('allies', []))
        known_names = [c['name'] for c in known_names] if known_names else []
        known_names.append(characters.get('protagonist', {}).get('name', '陈长生'))

    protagonist_name = '陈长生'

    # 1. 突破检测
    breakthroughs = extract_breakthroughs(body)
    if breakthroughs and protagonist_name in memory_bank.get('characters', {}):
        last = breakthroughs[-1]
        # 尝试解析境界
        for realm in REALM_NAMES:
            if realm in last:
                memory_bank['characters'][protagonist_name]['current_level'] = realm
                # 提取子境界
                sub = last.replace(realm, '')
                if sub:
                    memory_bank['characters'][protagonist_name]['current_sub_stage'] = sub
                break

    # 2. 物品变化
    gained, lost = extract_items(body)
    inv = memory_bank['characters'].get(protagonist_name, {}).get('inventory', [])
    for item in gained:
        if item not in inv:
            inv.append(item)
    for item in lost:
        if item in inv:
            inv.remove(item)
    if protagonist_name in memory_bank.get('characters', {}):
        memory_bank['characters'][protagonist_name]['inventory'] = inv

    # 3. 地点变化
    arrived, left = extract_locations(body)
    if arrived and protagonist_name in memory_bank.get('characters', {}):
        memory_bank['characters'][protagonist_name]['current_location'] = arrived[-1]

    # 4. 更新 last_seen_chapter
    for name in known_names:
        if name in body and name in memory_bank.get('characters', {}):
            memory_bank['characters'][name]['last_seen_chapter'] = chapter_num
    
    # 5. 同步新角色
    for name in known_names:
        if name not in memory_bank.get('characters', {}):
            # 从 characters.json 提取初始化状态
            if name == protagonist_name:
                prot = characters.get('protagonist', {})
                memory_bank['characters'][name] = {
                    'current_level': REALM_NAMES[0],
                    'current_sub_stage': '',
                    'inventory': [],
                    'relationships': {},
                    'known_secrets': [],
                    'current_location': '',
                    'qi_base': 100,
                    'lifespan_points': 0,
                    'accumulated_lifespan': 0,
                    'abilities_unlocked': prot.get('starting_abilities', []),
                    'last_seen_chapter': 0,
                }
            else:
                memory_bank['characters'][name] = {
                    'current_level': '未知',
                    'current_sub_stage': '',
                    'inventory': [],
                    'relationships': {},
                    'known_secrets': [],
                    'current_location': '',
                    'last_seen_chapter': 0,
                }

    # 6. 更新时间
    memory_bank['last_updated'] = datetime.now().isoformat()

    return memory_bank


def update_plot_threads(chapter_num, body, plot_threads):
    """检查伏笔回收入口并更新 plot_threads"""
    if not plot_threads or 'threads' not in plot_threads:
        return plot_threads

    for thread in plot_threads['threads']:
        # 检查是否在本章初次埋下
        if thread['first_hint_chapter'] == chapter_num:
            thread['status'] = 'hinted'
        # 检查是否有揭晓事件
        if thread.get('revelation_chapter') == chapter_num:
            thread['status'] = 'revealed'
        if thread.get('closure_chapter') == chapter_num:
            thread['status'] = 'closed'

    # 处理伏笔检查点
    checks = plot_threads.get('foreshadowing_checks', [])
    for check in checks:
        if check.get('planted_chapter') == chapter_num:
            check['status'] = 'planted'
        if check.get('expected_pickup') == chapter_num:
            check['status'] = 'picked'

    return plot_threads


def update_arc_matrix(chapter_num, body, arc_outline, protagonist_name='陈长生'):
    """更新 arc_outline 中的张力值和情绪"""
    if not arc_outline or 'arcs' not in arc_outline:
        return arc_outline

    # 找到本章所在的篇
    for arc in arc_outline['arcs']:
        for stage in arc.get('stages', []):
            cr = stage.get('chapter_range', [0, 0])
            if cr[0] <= chapter_num <= cr[1]:
                # 更新该章的张力（如果有）
                plans = stage.get('chapter_plans', [])
                for plan in plans:
                    if plan.get('ch') == chapter_num:
                        emotion = extract_emotion(body, protagonist_name)
                        if emotion:
                            plan['actual_emotion'] = emotion
                        # 如果还没有 actual_tension，使用 target
                        if 'actual_tension' not in plan:
                            plan['actual_tension'] = plan.get('tension_target', 5)
                        break
                break

    return arc_outline


def compute_quality_stats(chapter_num, body, meta):
    """计算本章质量统计"""
    cn_chars = len(re.findall(r'[\u4e00-\u9fff]', body))
    total_chars = len(body)
    paragraphs = body.count('\n\n') + 1
    avg_para_len = total_chars / max(paragraphs, 1)
    dialog_lines = len(re.findall(r'"[^"]*"', body))
    dialog_percent = (dialog_lines / max(total_chars, 1)) * 100

    return {
        'chapter': chapter_num,
        'cn_word_count': cn_chars,
        'total_chars': total_chars,
        'paragraphs': paragraphs,
        'avg_paragraph_len': round(avg_para_len, 1),
        'dialog_lines': dialog_lines,
        'dialog_percent': round(dialog_percent, 1),
    }


def generate_change_report(chapter_num, memory_bank_before, memory_bank_after):
    """生成变更报告"""
    changes = []
    chars_before = memory_bank_before.get('characters', {})
    chars_after = memory_bank_after.get('characters', {})

    for name, after in chars_after.items():
        before = chars_before.get(name, {})
        if not before:
            changes.append(f"  ✦ 新角色登场: {name}")
            continue
        for key in ['current_level', 'current_sub_stage', 'current_location', 'lifespan_points']:
            bv = before.get(key)
            av = after.get(key)
            if bv != av:
                changes.append(f"  ◆ {name}.{key}: {bv} → {av}")
        # 物品变化
        b_inv = set(before.get('inventory', []))
        a_inv = set(after.get('inventory', []))
        gained = a_inv - b_inv
        lost = b_inv - a_inv
        for item in gained:
            changes.append(f"  + {name} 获得: {item}")
        for item in lost:
            changes.append(f"  - {name} 失去: {item}")

    return changes


def process_chapter(nwd_path, dry_run=False):
    """处理单个章节"""
    if isinstance(nwd_path, Path):
        chapter_file = nwd_path
    else:
        chapter_file = Path(nwd_path) if not nwd_path.startswith('ch') else CHAPTERS_DIR / nwd_path
    if not chapter_file.exists():
        print(f"✗ 文件不存在: {chapter_file}")
        return None

    # 解析章节
    chapter = parse_nwd(chapter_file)
    chapter_num = int(chapter['meta'].get('chapter_number', 0))
    print(f"\n{'='*50}")
    print(f"处理章节: {chapter['title']} (ch{chapter_num:03d})")
    print(f"{'='*50}")

    # 加载数据
    memory_bank = load_json(MEMORY_BANK)
    characters = load_json(CHARACTERS_FILE)
    plot_threads = load_json(PLOT_THREADS)
    arc_outline = load_json(ARC_OUTLINE)

    # 备份
    mb_before = deepcopy(memory_bank)

    # 更新
    memory_bank = update_memory_bank(chapter_num, chapter['body'], chapter['meta'],
                                      memory_bank, characters)
    plot_threads = update_plot_threads(chapter_num, chapter['body'], plot_threads)
    arc_outline = update_arc_matrix(chapter_num, chapter['body'], arc_outline)

    # 质量统计
    stats = compute_quality_stats(chapter_num, chapter['body'], chapter['meta'])
    meme_candidates = suggest_meme_usage_candidates(chapter_num, chapter['body'])
    stats['meme_usage_candidates'] = meme_candidates

    # 变更报告
    changes = generate_change_report(chapter_num, mb_before, memory_bank)
    print(f"\n变更摘要:")
    if changes:
        for c in changes:
            print(c)
    else:
        print("  无重大变更")

    print(f"\n质量统计:")
    print(f"  中文字数: {stats['cn_word_count']}")
    print(f"  段落数: {stats['paragraphs']}")
    print(f"  对话密度: {stats['dialog_percent']}%")

    # 写入
    if not dry_run:
        save_json(MEMORY_BANK, memory_bank)
        save_json(PLOT_THREADS, plot_threads)
        save_json(ARC_OUTLINE, arc_outline)
        # 保存统计
        OUTPUT_STATS.mkdir(parents=True, exist_ok=True)
        stats_file = OUTPUT_STATS / f"ch{chapter_num:03d}_stats.json"
        save_json(stats_file, stats)
        candidate_file = OUTPUT_STATS / "meme-candidates" / f"ch{chapter_num:03d}.json"
        save_json(candidate_file, meme_candidates)
        print(f"\n  ✓ 已写入 memory_bank / plot_threads / arc_outline")
    else:
        print(f"\n  (DRY RUN — 未写入文件)")

    return {
        'chapter_num': chapter_num,
        'title': chapter['title'],
        'stats': stats,
        'meme_usage_candidates': meme_candidates,
        'changes': changes,
    }


def process_all():
    """处理所有已有章节"""
    nwd_files = sorted(list(CHAPTERS_DIR.glob('ch*.nwd')) + list(CHAPTERS_DIR.glob('chapter-*.nwd')))
    print(f"扫描到 {len(nwd_files)} 个章节文件")
    results = []
    for f in nwd_files:
        result = process_chapter(f)
        if result:
            results.append(result)
    return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description="章节自动更新同步管线")
    parser.add_argument("chapters", nargs='*', help="章节文件路径或名称")
    parser.add_argument("--all", action="store_true", help="扫描全部已有章节")
    parser.add_argument("--dry-run", action="store_true", help="预览不写入")
    parser.add_argument("--stats-only", action="store_true", help="仅输出统计，不更新")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)

    if args.all:
        process_all()
    elif args.chapters:
        for ch in args.chapters:
            process_chapter(ch, dry_run=args.dry_run)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

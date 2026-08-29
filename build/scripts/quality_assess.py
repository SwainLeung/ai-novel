#!/usr/bin/env python3
"""
质量评估管线 — 对已写章节进行多维度质量分析

功能:
1. 张力曲线分析: 检查每章张力评分是否符合目标范围
2. 人物弧线追踪: 检查角色情感/能力变化是否符合弧线设计
3. 节奏评估: 全书/单卷的节奏是否合理
4. 平台合规检查: 字数/格式是否符合目标平台要求
5. 伏笔追踪: 已埋设和已回收的伏笔

用法:
    python quality_assess.py [--chapter N] [--volume N] [--report]
"""

import json
import os
import sys
import re
from datetime import datetime

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        _stream.reconfigure(encoding='utf-8', errors='replace')

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
PROJECT_DIR = os.path.dirname(BASE_DIR)

# Paths
CHAPTERS_DIR = os.path.join(BASE_DIR, "content", "chapters")
MEMORY_BANK = os.path.join(BASE_DIR, "workspace", "memory_bank.json")
ARC_MATRIX = os.path.join(BASE_DIR, "workspace", "arc_matrix.json")
TENSION_MAP = os.path.join(BASE_DIR, "workspace", "tension_map.json")
VOLUME_FILE = os.path.join(BASE_DIR, "pages", "volume-outline.json")
CHARACTERS_FILE = os.path.join(BASE_DIR, "dict", "characters.json")
WORLD_FILE = os.path.join(BASE_DIR, "dict", "world.json")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")

# Platform requirements
PLATFORM_REQUIREMENTS = {
    "fanqiao": {
        "name": "番茄小说",
        "chapter_words": {"min": 2000, "max": 3000},
        "daily_words": 4000,
        "title_format": r"第\d+章\s*.+",
        "paragraph_indent": True,
        "author_note": True,
        "hook_frequency": "每3-5章需要一个剧情钩子"
    },
    "qidian": {
        "name": "起点中文网",
        "chapter_words": {"min": 3000, "max": 4000},
        "daily_words": 4000,
        "title_format": r"第\d+章\s*.+",
        "paragraph_indent": True,
        "author_note": True,
        "hook_frequency": "每章末尾留悬念"
    },
    "qimao": {
        "name": "七猫小说",
        "chapter_words": {"min": 1500, "max": 2500},
        "daily_words": 3000,
        "title_format": r"第\d+章\s*.+",
        "paragraph_indent": True,
        "author_note": False,
        "hook_frequency": "快节奏，每章必须有冲突"
    }
}


def load_json(path):
    with open(path, 'r', encoding='utf-8-sig') as f:
        return json.load(f)


def load_json_or_default(path, default, label):
    """Load legacy workspace data while making compatibility fallbacks visible."""
    if not os.path.exists(path):
        print(f"警告: 缺少{label} {path}，使用兼容默认值；本次结果不包含该维度的真实数据。")
        return default, {"status": "fallback", "path": path, "reason": "missing"}
    try:
        return load_json(path), {"status": "loaded", "path": path}
    except (OSError, json.JSONDecodeError) as exc:
        print(f"警告: 无法读取{label} {path}（{exc}），使用兼容默认值。")
        return default, {"status": "fallback", "path": path, "reason": str(exc)}


def load_chapter_nwd(filepath):
    """解析 .nwd 文件"""
    meta = {}
    current_section = None
    section_buffer = []

    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    for idx, line in enumerate(lines):
        line = line.rstrip('\n')
        stripped = line.strip()

        if re.match(r'^\[(\w+)\]$', stripped):
            if current_section and section_buffer:
                meta[current_section] = '\n'.join(section_buffer)
            if current_section is None and stripped == '[Title]':
                current_section = stripped[1:-1]
                section_buffer = []
                continue
            current_section = stripped[1:-1]
            section_buffer = []
            continue

        if current_section is None and stripped:
            meta['title_raw'] = stripped
            continue

        if current_section:
            section_buffer.append(line)

    if current_section and section_buffer:
        meta[current_section] = '\n'.join(section_buffer)

    # 章节号
    chapter_meta_text = meta.get('ChapterMeta', '')
    ch_match = re.search(r'chapter_number:(\d+)', chapter_meta_text)
    meta['chapter_number'] = int(ch_match.group(1)) if ch_match else 0

    # 标题
    if meta.get('title_raw'):
        meta['title'] = meta['title_raw']
    elif 'Title' in meta and meta['Title'].strip():
        meta['title'] = meta['Title'].strip().split('\n')[0]
    else:
        meta['title'] = f"第{meta.get('chapter_number', '?')}章"

    # 正文优先读取当前格式的 Body section；兼容旧格式的 Title 内嵌正文。
    if 'Body' in meta and meta['Body'].strip():
        meta['body'] = meta['Body'].strip()
    elif 'Title' in meta:
        title_content = meta['Title'].strip()
        lines = title_content.split('\n')
        if len(lines) > 1:
            meta['body'] = '\n'.join(lines[1:])
        else:
            meta['body'] = ''
    else:
        meta['body'] = ''

    return meta


def get_chapters(chapter_num=None):
    """获取章节列表"""
    if not os.path.exists(CHAPTERS_DIR):
        return []
    chapters = []
    for fname in sorted(os.listdir(CHAPTERS_DIR)):
        if fname.endswith('.nwd'):
            if chapter_num is not None:
                # 从文件名提取章节号: ch001.nwd
                num_match = re.search(r'(\d+)', fname)
                if num_match and int(num_match.group(1)) != chapter_num:
                    continue
            fpath = os.path.join(CHAPTERS_DIR, fname)
            meta = load_chapter_nwd(fpath)
            chapters.append(meta)
    return chapters


def analyze_tension(chapters, tension_map):
    """张力曲线分析"""
    print("\n" + "=" * 60)
    print("张力曲线分析")
    print("=" * 60)

    targets = tension_map.get("volume_1_target", {})
    issues = []

    for chap in chapters:
        cn = chap['chapter_number']
        body = chap.get('body', '')
        word_count = len(body.replace(' ', '').replace('\n', ''))

        # 判断当前章节属于哪个区间
        if cn <= 10:
            target = targets.get("ch1_ch10", {})
        elif cn <= 20:
            target = targets.get("ch11_ch20", {})
        elif cn <= 30:
            target = targets.get("ch21_ch30", {})
        else:
            target = targets.get("ch31_ch40", {})

        min_tension = target.get("target_range", [5, 7])[0]
        max_tension = target.get("target_range", [5, 7])[1]
        pattern = target.get("pattern", "")

        # 估算张力: 根据正文中的关键词
        tension_score = estimate_tension(body)

        status = "OK"
        if tension_score < min_tension:
            status = "LOW"
            issues.append(f"  第{cn}章: 张力{tension_score}/10 (目标{min_tension}-{max_tension}) ⚠️ 偏低 — {pattern}")
        elif tension_score > max_tension + 2:
            status = "HIGH"
            issues.append(f"  第{cn}章: 张力{tension_score}/10 (目标{min_tension}-{max_tension}) ⚠️ 偏高 — {pattern}")
        else:
            issues.append(f"  第{cn}章: 张力{tension_score}/10 (目标{min_tension}-{max_tension}) ✓ {pattern}")

    for issue in issues:
        print(issue)

    return issues


def estimate_tension(text):
    """基于关键词估算章节张力 (1-10)"""
    if not text or len(text) < 50:
        return 0  # 正文未填充

    tension_keywords = {
        "战斗": 3, "杀": 3, "死": 3, "血": 2, "战": 2, "斗": 2,
        "怒": 2, "恨": 2, "杀意": 3, "拼命": 3, "绝境": 3,
        "危机": 2, "危险": 2, "逃": 1, "跑": 1,
        "惊喜": 1, "笑": 0, "平静": 0, "日常": 0, "修炼": 1,
        "震惊": 2, "难以置信": 2, "爆发": 3, "突破": 2,
        "背叛": 3, "阴谋": 2, "陷阱": 2, "埋伏": 3,
        "爱": 0, "温柔": 0, "温馨": 0, "回忆": 1,
        "决": 2, "战死": 4, "陨落": 3, "惊天": 3
    }

    score = 0
    for keyword, weight in tension_keywords.items():
        count = text.count(keyword)
        score += count * weight

    # 归一化到 1-10
    if score == 0:
        return 0
    return min(10, max(1, round(score / 2)))


def analyze_arc_matrix(chapters, arc_matrix):
    """人物弧线追踪分析"""
    print("\n" + "=" * 60)
    print("人物弧线追踪")
    print("=" * 60)

    for char_key, char_data in arc_matrix.items():
        if char_key == "_meta":
            continue
        name = char_data.get("name", char_key)
        tracking = char_data.get("chapter_tracking", {})
        target = char_data.get("target_final", {})

        tracked_chapters = sorted(tracking.keys(), key=lambda x: int(x) if str(x).isdigit() else 0)

        if not tracked_chapters:
            print(f"  {name}: 尚未有章节追踪数据")
            continue

        print(f"\n  {name}:")
        print(f"    已追踪章节: {tracked_chapters}")
        print(f"    目标弧线: {target}")

        # 检查是否有跳跃或断层
        if len(tracked_chapters) > 1:
            gaps = []
            for i in range(1, len(tracked_chapters)):
                curr = int(tracked_chapters[i]) if str(tracked_chapters[i]).isdigit() else 0
                prev = int(tracked_chapters[i-1]) if str(tracked_chapters[i-1]).isdigit() else 0
                if curr - prev > 5:
                    gaps.append(f"第{prev}章→第{curr}章 ({curr-prev}章间隔)")
            if gaps:
                print(f"    ⚠️ 追踪断档: {', '.join(gaps)}")
            else:
                print(f"    ✓ 追踪连续")


def analyze_platform_compliance(chapters, platform='fanqiao'):
    """平台合规检查"""
    print("\n" + "=" * 60)
    print(f"平台合规检查 ({PLATFORM_REQUIREMENTS[platform]['name']})")
    print("=" * 60)

    req = PLATFORM_REQUIREMENTS[platform]
    issues = []

    for chap in chapters:
        cn = chap['chapter_number']
        body = chap.get('body', '')
        word_count = len(body.replace(' ', '').replace('\n', ''))
        title = chap.get('title', '')

        # 字数检查
        if word_count == 0:
            issues.append(f"  第{cn}章: 字数=0 (正文未填充) ℹ️ 占位符模式")
        elif word_count < req['chapter_words']['min']:
            issues.append(f"  第{cn}章: {word_count}字 — 低于最低要求 {req['chapter_words']['min']} ⚠️")
        elif word_count > req['chapter_words']['max']:
            issues.append(f"  第{cn}章: {word_count}字 — 超过最高要求 {req['chapter_words']['max']} ⚠️")
        else:
            print(f"  第{cn}章: {word_count}字 ✓")

        # 标题格式
        if not re.match(req['title_format'], title):
            issues.append(f"  第{cn}章: 标题 '{title}' 不符合格式要求 ⚠️")

    if not issues:
        print("  ✓ 所有章节符合平台要求")

    return issues


def analyze_foreshadowing(memory_bank):
    """伏笔追踪"""
    print("\n" + "=" * 60)
    print("伏笔追踪")
    print("=" * 60)

    planted = memory_bank.get('foreshadowing', {}).get('planted', [])
    resolved = memory_bank.get('foreshadowing', {}).get('resolved', [])

    if not planted and not resolved:
        print("  暂无伏笔记录")
        return

    print(f"  已埋设伏笔: {len(planted)}")
    for f in planted:
        print(f"    - {f}")

    print(f"  已回收伏笔: {len(resolved)}")
    for f in resolved:
        print(f"    - {f}")

    if planted and resolved:
        unrecovered = len(planted) - len(resolved)
        if unrecovered > 0:
            print(f"  ⚠️ 还有 {unrecovered} 个伏笔未回收")
        else:
            print(f"  ✓ 所有伏笔已回收")


def generate_quality_report(chapters, tension_map, arc_matrix, memory_bank, platform='fanqiao'):
    """生成综合质量报告"""
    print("\n" + "=" * 60)
    print("综合质量报告")
    print("=" * 60)

    total_words = sum(len(c.get('body', '').replace(' ', '').replace('\n', '')) for c in chapters)
    avg_words = total_words // len(chapters) if chapters else 0

    print(f"  总章节数: {len(chapters)}")
    print(f"  总字数: {total_words}")
    print(f"  平均每章: {avg_words} 字")
    print(f"  目标平台: {PLATFORM_REQUIREMENTS[platform]['name']}")

    # 整体评分
    score = 100
    penalties = []

    if avg_words < 2000:
        score -= 20
        penalties.append("平均字数不足2000")
    if total_words == 0:
        score -= 30
        penalties.append("正文尚未填充（占位符模式）")

    tension_issues = analyze_tension(chapters, tension_map)
    if tension_issues:
        low_tension = [i for i in tension_issues if '偏低' in i]
        if low_tension:
            score -= len(low_tension) * 5
            penalties.append(f"{len(low_tension)}章张力偏低")

    analyze_arc_matrix(chapters, arc_matrix)
    analyze_platform_compliance(chapters, platform)
    analyze_foreshadowing(memory_bank)

    if penalties:
        print(f"\n  ⚠️ 扣分项: {'; '.join(penalties)}")

    print(f"\n  综合评分: {score}/100")

    if score >= 80:
        print("  评级: ★★★★★ 优秀")
    elif score >= 60:
        print("  评级: ★★★★☆ 良好")
    elif score >= 40:
        print("  评级: ★★★☆☆ 一般")
    else:
        print("  评级: ★★☆☆☆ 需改进")

    return score


def main():
    chapter_num = None
    platform = 'fanqiao'
    generate_report = False

    args = sys.argv[1:]
    for i, arg in enumerate(args):
        if arg == '--chapter' and i + 1 < len(args):
            chapter_num = int(args[i + 1])
        elif arg == '--platform' and i + 1 < len(args):
            platform = args[i + 1]
        elif arg == '--report':
            generate_report = True

    chapters = get_chapters(chapter_num)
    if not chapters:
        print("错误: 没有找到章节文件。")
        sys.exit(1)

    tension_map, tension_source = load_json_or_default(
        TENSION_MAP, {"volume_1_target": {}}, "张力图"
    )
    arc_matrix, arc_source = load_json_or_default(ARC_MATRIX, {}, "人物弧线矩阵")
    memory_bank, memory_source = load_json_or_default(MEMORY_BANK, {}, "记忆库")

    print(f"\n质量评估 — {len(chapters)} 章 | 平台: {PLATFORM_REQUIREMENTS[platform]['name']}")

    score = generate_quality_report(chapters, tension_map, arc_matrix, memory_bank, platform)

    # 保存评分
    stats_dir = os.path.join(BASE_DIR, "output", "stats")
    os.makedirs(stats_dir, exist_ok=True)
    report_path = os.path.join(stats_dir, "quality_report.json")
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "chapters": len(chapters),
            "score": score,
            "platform": platform,
            "compatibility_inputs": {
                "tension_map": tension_source,
                "arc_matrix": arc_source,
                "memory_bank": memory_source,
            },
        }, f, ensure_ascii=False, indent=2)
    print(f"\n报告已保存: {report_path}")


if __name__ == "__main__":
    main()

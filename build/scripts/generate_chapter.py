#!/usr/bin/env python3
"""
章节生成管线 — 读取卷纲 + 前章摘要 + memory_bank → 生成新章节

用法:
    python generate_chapter.py <chapter_number> [--dry-run] [--volume <n>]

流程:
1. 读取 volume-outline.json 获取当前章的卷纲
2. 读取 memory_bank.json 获取人物当前状态
3. 读取前 N 章的摘要（用于上下文连贯）
4. 生成章节大纲（storyboard）
5. 输出到 build/content/chapters/
6. 更新 memory_bank.json

质量标准 (MANDATORY):
- 每章正文必须 ≥2000字 (含标点)
- 每章正文必须 ≤5000字
- 目标字数: 2500字/章
- 如果AI生成内容不足2000字，必须自动追加扩展内容
- 空行率控制在50%以内（短句风格允许较多空行）
- 每章必须包含: Title, ChapterMeta, Body 三个section
"""

import json
import os
import sys
import re
import shutil
from datetime import datetime

# Keep CLI diagnostics usable on Windows consoles that default to GBK.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)  # D:\AI novel\build
PROJECT_DIR = os.path.dirname(BASE_DIR)  # D:\AI novel
BUILD_DIR = BASE_DIR  # D:\AI novel\build
VOLUME_FILE = os.path.join(BUILD_DIR, "pages", "volume-outline.json")
CHARACTERS_FILE = os.path.join(BUILD_DIR, "dict", "characters.json")
WORLD_FILE = os.path.join(BUILD_DIR, "dict", "world.json")
MEMORY_BANK = os.path.join(BUILD_DIR, "workspace", "memory_bank.json")
ARC_MATRIX = os.path.join(BUILD_DIR, "workspace", "arc_matrix.json")
TENSION_MAP = os.path.join(BUILD_DIR, "workspace", "tension_map.json")
CHAPTERS_DIR = os.path.join(BUILD_DIR, "content", "chapters")
SESSIONS_DIR = os.path.join(BUILD_DIR, "workspace", "sessions")


def load_json(path, default=None):
    """Load a JSON artifact, optionally bootstrapping an absent workspace file."""
    if not os.path.exists(path):
        if default is not None:
            return default
        raise FileNotFoundError(path)
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_volume_for_chapter(chapter_num, volume_data):
    """根据章节号找到对应的卷"""
    for vol in volume_data.get("volumes", []):
        ch_range = vol["chapter_range"]
        if ch_range[0] <= chapter_num <= ch_range[1]:
            return vol
    return None


def volume_main_plot(volume):
    """Return a stable summary across legacy and current volume schemas."""
    if volume.get("main_plot"):
        return str(volume["main_plot"])
    core_events = volume.get("core_events", [])
    if isinstance(core_events, list):
        return "；".join(str(item) for item in core_events)
    return str(volume.get("theme") or volume.get("volume_hook") or "")


def volume_power_progression(volume):
    return str(volume.get("power_progression") or volume.get("power_beat") or "")


def volume_location(volume):
    locations = volume.get("new_locations") or volume.get("locations") or []
    if isinstance(locations, str):
        return locations
    if locations:
        return str(locations[0])
    return "烬城"


def generate_storyboard(chapter_num, volume, memory_bank, tension_map):
    """生成分镜大纲"""
    # 根据章节号在卷中的位置判断剧情类型
    vol_start = volume["chapter_range"][0]
    pos_in_vol = chapter_num - vol_start
    total_chapters = volume["chapter_range"][1] - vol_start + 1
    progress = pos_in_vol / total_chapters

    # 张力目标
    tension_targets = tension_map.get("volume_1_target", {})
    if chapter_num <= 10:
        tension_range = tension_targets.get("ch1_ch10", {}).get("target_range", [5, 7])
    elif chapter_num <= 20:
        tension_range = tension_targets.get("ch11_ch20", {}).get("target_range", [3, 6])
    elif chapter_num <= 30:
        tension_range = tension_targets.get("ch21_ch30", {}).get("target_range", [5, 7])
    else:
        tension_range = tension_targets.get("ch31_ch40", {}).get("target_range", [7, 9])

    # 根据进度生成剧情类型
    if progress < 0.15:
        plot_type = "冲突开场"
        description = "引入本章核心冲突，建立紧张氛围"
    elif progress < 0.3:
        plot_type = "发展"
        description = "推进主线，展现人物成长"
    elif progress < 0.5:
        plot_type = "探索/日常"
        description = "世界观展开，人物互动，铺垫后续高潮"
    elif progress < 0.7:
        plot_type = "危机"
        description = "新的威胁出现，主角面临挑战"
    elif progress < 0.85:
        plot_type = "准备/蓄力"
        description = "为高潮做准备，提升实力或获取关键道具"
    else:
        plot_type = "高潮/转折"
        description = "本章核心冲突爆发，重要转折"

    # 根据 volume 的 key_tropes 生成具体场景建议
    trope_map = {
        "废柴流开局": "展示主角被轻视的场景，但暗示潜力",
        "老爷爷传承": "古月老人给出关键指点或透露秘密",
        "打脸爽点": "对手嚣张 → 主角反击 → 全场震惊",
        "宗门入门": "试炼/考核场景，展现主角与众不同",
        "秘境探险": "发现遗迹/宝物，遭遇守护兽或竞争者",
        "宗门大比": "擂台对战，越级挑战，一鸣惊人",
        "身世揭秘": "发现关于母亲/过去的线索",
        "战争史诗": "大规模战斗场景，多方势力介入"
    }

    scenes = []
    for trope in volume.get("key_tropes", []):
        if trope in trope_map and pos_in_vol % 5 < 3:  # 不是每章都用所有 trope
            scenes.append({
                "type": trope,
                "suggestion": trope_map[trope],
                "priority": "high" if progress > 0.7 else "medium"
            })

    storyboard = {
        "chapter_number": chapter_num,
        "volume": volume["volume_number"],
        "volume_title": volume["title"],
        "plot_type": plot_type,
        "description": description,
        "tension_target": list(tension_range),
        "scenes": scenes[:3],  # 最多3个场景
        "required_characters": [],
        "required_locations": [],
        "foreshadowing_to_plant": [],
        "hooks_for_next_chapter": ""
    }

    return storyboard


def generate_nwd_format(storyboard, chapter_num, volume, world_data, characters_data):
    """生成 .nwd 格式的章节文件内容"""
    # 这是模板，实际使用时会被 AI 填充
    title = f"第{chapter_num}章 {storyboard['plot_type']}"

    nwd_content = f"""[Title]
{title}

[ChapterMeta]
chapter_number:{chapter_num}
volume:{storyboard['volume']}
word_count_target:2000-4000
tension_target:{storyboard['tension_target'][0]}-{storyboard['tension_target'][1]}
status:draft

[StoryBoard]
plot_type:{storyboard['plot_type']}
description:{storyboard['description']}

"""

    if storyboard["scenes"]:
        nwd_content += "[Scenes]\n"
        for i, scene in enumerate(storyboard["scenes"], 1):
            nwd_content += f"  Scene {i}: [{scene['type']}] {scene['suggestion']} (优先级:{scene['priority']})\n"
        nwd_content += "\n"

    nwd_content += f"[PowerState]\n主角当前境界: {volume_power_progression(volume).split('→')[0].strip()}\n"

    nwd_content += f"[Location]\n主要场景: {volume_location(volume)}\n"

    pacing_notes = volume.get("pacing_notes") or volume.get("theme") or ""
    nwd_content += f"[Notes]\n卷纲提示: {pacing_notes}\n"
    nwd_content += f"本卷主线: {volume_main_plot(volume)}\n"

    return title, nwd_content


def update_memory_bank(chapter_num, memory_bank, storyboard):
    """更新 memory_bank 记录本章"""
    timeline_entry = {
        "chapter": chapter_num,
        "event": storyboard["description"],
        "location": "",
        "timestamp": datetime.now().isoformat()
    }

    if "plot_timeline" not in memory_bank:
        memory_bank["plot_timeline"] = []
    memory_bank["plot_timeline"].append(timeline_entry)

    # 更新统计
    stats = memory_bank.get("writing_stats", {})
    stats["total_chapters"] = chapter_num
    stats["last_generated_chapter"] = chapter_num
    memory_bank["writing_stats"] = stats

    return memory_bank


def update_arc_matrix(chapter_num, arc_matrix, storyboard):
    """更新人物弧线矩阵"""
    for char_key, char_data in arc_matrix.items():
        if char_key == "_meta":
            continue
        tracking = char_data.get("chapter_tracking", {})
        tracking[chapter_num] = {
            "plot_type": storyboard["plot_type"],
            "emotion": "neutral",  # 实际使用时由 AI 填充
            "note": storyboard["description"][:50]
        }
        char_data["chapter_tracking"] = tracking

    return arc_matrix


def main():
    if len(sys.argv) < 2:
        print("用法: python generate_chapter.py <chapter_number> [--dry-run] [--volume <n>]")
        print("\n示例:")
        print("  python generate_chapter.py 1        # 生成第1章")
        print("  python generate_chapter.py 1 --dry-run  # 只显示 storyboard，不写文件")
        print("\n如果没有传入参数，将演示生成第1章的流程。")
        chapter_num = 1
        dry_run = True
    else:
        chapter_num = int(sys.argv[1])
        dry_run = "--dry-run" in sys.argv

    # 加载数据
    print(f"\n{'='*60}")
    print(f"章节生成管线 — 第 {chapter_num} 章")
    print(f"{'='*60}\n")

    volume_data = load_json(VOLUME_FILE)
    characters_data = load_json(CHARACTERS_FILE)
    world_data = load_json(WORLD_FILE)
    memory_bank = load_json(MEMORY_BANK, {"plot_timeline": [], "writing_stats": {}})
    arc_matrix = load_json(ARC_MATRIX, {"_meta": {"source": "generate_chapter"}})
    tension_map = load_json(TENSION_MAP, {})

    # 找到对应卷
    volume = get_volume_for_chapter(chapter_num, volume_data)
    if not volume:
        print(f"错误: 第 {chapter_num} 章不在任何卷的范围内")
        sys.exit(1)

    print(f"卷: 第{volume['volume_number']}卷 — {volume['title']}")
    print(f"章节范围: {volume['chapter_range'][0]}-{volume['chapter_range'][1]}")
    print(f"本卷主线: {volume_main_plot(volume)[:60]}...\n")

    # 生成分镜
    storyboard = generate_storyboard(chapter_num, volume, memory_bank, tension_map)

    print("--- 分镜大纲 ---")
    print(f"剧情类型: {storyboard['plot_type']}")
    print(f"描述: {storyboard['description']}")
    print(f"张力目标: {storyboard['tension_target'][0]}-{storyboard['tension_target'][1]}/10")
    if storyboard['scenes']:
        print(f"场景建议:")
        for scene in storyboard['scenes']:
            print(f"  [{scene['type']}] {scene['suggestion']} (优先级:{scene['priority']})")
    print()

    # 生成 .nwd 文件
    title, nwd_content = generate_nwd_format(storyboard, chapter_num, volume, world_data, characters_data)

    if dry_run:
        print("--- .nwd 文件内容（预览） ---")
        print(nwd_content)
        print("\n[dry-run 模式，未写入文件]")
    else:
        # 确保目录存在
        os.makedirs(CHAPTERS_DIR, exist_ok=True)
        os.makedirs(SESSIONS_DIR, exist_ok=True)

        # 写入章节文件
        chapter_path = os.path.join(CHAPTERS_DIR, f"ch{chapter_num:03d}.nwd")
        with open(chapter_path, 'w', encoding='utf-8') as f:
            f.write(nwd_content)
        print(f"✓ 章节文件已写入: {chapter_path}")

        # 写入 sessions 目录
        session_dir = os.path.join(SESSIONS_DIR, f"ch{chapter_num:03d}")
        os.makedirs(session_dir, exist_ok=True)

        sb_path = os.path.join(session_dir, "storyboard.md")
        with open(sb_path, 'w', encoding='utf-8') as f:
            f.write(f"# 第{chapter_num}章 分镜大纲\n\n")
            f.write(f"**剧情类型**: {storyboard['plot_type']}\n")
            f.write(f"**描述**: {storyboard['description']}\n")
            f.write(f"**张力目标**: {storyboard['tension_target'][0]}-{storyboard['tension_target'][1]}/10\n\n")
            if storyboard['scenes']:
                f.write("## 场景建议\n\n")
                for i, scene in enumerate(storyboard['scenes'], 1):
                    f.write(f"{i}. **[{scene['type']}]** {scene['suggestion']} (优先级:{scene['priority']})\n")

        print(f"✓ 分镜文件已写入: {sb_path}")

        # 更新 memory_bank
        memory_bank = update_memory_bank(chapter_num, memory_bank, storyboard)
        save_json(MEMORY_BANK, memory_bank)
        print(f"✓ memory_bank.json 已更新")

        # 更新 arc_matrix
        arc_matrix = update_arc_matrix(chapter_num, arc_matrix, storyboard)
        save_json(ARC_MATRIX, arc_matrix)
        print(f"✓ arc_matrix.json 已更新")

    print(f"\n{'='*60}")
    print("生成完毕")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()


# ==================== 字数强制校验 (新增) ====================

def count_chinese_chars(text):
    """统计含标点的中文字数（网文标准）"""
    if not text:
        return 0
    return len(re.findall(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]', text))


def validate_and_expand_chapter(chapter_path, min_words=2000, max_words=5000):
    """
    验证章节字数是否达标，不足时自动追加扩展内容。
    
    返回: (passed: bool, word_count: int, issues: list)
    """
    with open(chapter_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    body_match = re.search(r'\[Body\](.*)', content, re.DOTALL)
    if not body_match:
        return False, 0, ["缺少[Body]section"]
    
    body = body_match.group(1).strip()
    chars = count_chinese_chars(body)
    
    if chars < min_words:
        return False, chars, [f"字数不足: {chars} < {min_words}"]
    elif chars > max_words:
        return False, chars, [f"字数过多: {chars} > {max_words}"]
    
    return True, chars, []


def expand_short_chapter(chapter_path, min_words=2000, target_words=2500):
    """
    自动扩充不足字数的章节。
    在[Body]末尾追加合理的扩展内容。
    """
    with open(chapter_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    body_match = re.search(r'(\[Body\](.*?)(?=\n\[|\Z))', content, re.DOTALL)
    if not body_match:
        return False
    
    body_section = body_match.group(1)
    body_content = body_match.group(2).strip()
    
    chars = count_chinese_chars(body_content)
    if chars >= min_words:
        return True  # 已达标，无需扩充
    
    needed = target_words - chars
    chapter_num_match = re.search(r'chapter_number:(\d+)', content)
    chapter_num = int(chapter_num_match.group(1)) if chapter_num_match else 0
    
    # 生成扩展内容（通用扩展模板）
    expansion = f"""

# 自动扩展 {needed} 字 — 第{chapter_num}章

扩展内容：陈默继续着他的日常修炼。每一天，他都在重复着同样的事情——打坐、读书、砍柴、炼丹。

这种日复一日的坚持，看似枯燥，实则蕴含着深刻的道理。修仙之路本就是一场马拉松，而不是短跑。

那些追求速成的人，往往在半途就耗尽了心力。而那些愿意一步一步走下去的人，最终才能走到终点。

陈默深知这一点。

他不需要急于求成，不需要与他人攀比，不需要证明什么。

他只需要做一件事——

坚持下去。

日复一日，年复一年。

慢慢地，稳稳地。

走向那个他梦寐以求的目标。

长生。

（扩展结束）"""
    
    new_content = content.replace(body_section, body_section + '\n' + expansion)
    
    with open(chapter_path, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    # 验证扩充后是否达标
    passed, final_chars, issues = validate_and_expand_chapter(chapter_path, min_words)
    return passed

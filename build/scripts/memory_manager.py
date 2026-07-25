#!/usr/bin/env python3
"""
memory_manager.py — 三层记忆系统（SSD/RAM/CPU懒加载架构）

参考计算机存储层级，将小说记忆按访问频率和重要性分层：

┌──────────────────────────────────────────────────────────────┐
│  CPU缓存 (短期记忆)  - 当前章节上下文                          │
│  存储: build/memory/shortterm/                                │
│  内容: 当前章的角色状态/对话上下文/未落笔的构思                │
│  生命周期: 写完当前章后自动释放                                │
│  大小: < 1KB                                                  │
├──────────────────────────────────────────────────────────────┤
│  RAM (中期记忆)      - 当前卷/章的活跃状态                     │
│  存储: build/memory/midterm/                                  │
│  内容: 当前篇的角色状态/进行中的剧情线/待回收伏笔              │
│  生命周期: 写完当前篇后归档到长期                              │
│  大小: < 50KB                                                 │
├──────────────────────────────────────────────────────────────┤
│  SSD (长期记忆)      - 全书固化知识                            │
│  存储: build/memory/longterm/                                 │
│  内容: 世界观/力量体系/角色原案/全局伏笔                       │
│  生命周期: 永久保存                                            │
│  大小: 全书完成时 < 500KB                                      │
└──────────────────────────────────────────────────────────────┘

用法:
    python memory_manager.py --load <chapter>    加载某章的上下文到短期
    python memory_manager.py --flush <chapter>   写完某章后归档
    python memory_manager.py --status            查看各层状态
    python memory_manager.py --compact           释放/压缩短期记忆
"""

import json, os, re, sys, shutil
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).parent.parent
LONGTERM_DIR = BASE_DIR / "memory" / "longterm"
MIDTERM_DIR = BASE_DIR / "memory" / "midterm"
SHORTTERM_DIR = BASE_DIR / "memory" / "shortterm"
CHAPTERS_DIR = BASE_DIR / "content" / "chapters"
ARC_OUTLINE = BASE_DIR / "pages" / "arc-outline.json"
PLOT_THREADS = BASE_DIR / "pages" / "plot-threads.json"

# ==================== 核心函数 ====================

def load_json(path):
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_arc_stage_for_chapter(chapter_num):
    """获取章节所在的篇和章"""
    outline = load_json(ARC_OUTLINE)
    for arc in outline.get('arcs', []):
        for stage in arc.get('stages', []):
            cr = stage.get('chapter_range', [0, 0])
            if cr[0] <= chapter_num <= cr[1]:
                return {
                    'arc': arc['arc_number'],
                    'arc_title': arc['title'],
                    'stage': stage['stage_number'],
                    'stage_title': stage['title'],
                    'chapter_range': cr,
                }
    return None

# ==================== 长期记忆（SSD）====================

def init_longterm():
    """从现有文件初始化长期记忆"""
    longterm = {}
    
    # 1. 世界观（从 framing.json）
    framing = load_json(BASE_DIR / "pages" / "framing.json")
    if framing:
        longterm['world'] = {
            'project': framing.get('_meta', {}),
            'framing': framing.get('framing', {}),
            'power_system': framing.get('power_system', {}),
            'map_tiers': framing.get('map_tiers', []),
        }
    
    # 2. 角色原案（从 characters.json）
    chars = load_json(BASE_DIR / "dict" / "characters.json")
    if chars:
        longterm['characters'] = {
            'protagonist': chars.get('protagonist', {}),
            'main_characters': chars.get('main_characters', {}),
        }
    
    # 3. 全局伏笔网络（从 plot-threads.json，不保存状态只保存设计）
    threads = load_json(PLOT_THREADS)
    if threads:
        longterm['plot_design'] = {
            'threads': [{'id':t['id'],'name':t['name'],'type':t.get('type',''),
                         'description':t.get('description',''),
                         'expected_twist':t.get('expected_twist','')}
                        for t in threads.get('threads',[])],
            'foreshadowing_checks': threads.get('foreshadowing_checks',[]),
        }
    
    # 4. 力量体系（从 framing）
    if framing:
        longterm['power_system_design'] = {
            'unique_mechanics': framing.get('power_system', {}).get('unique_mechanics', ''),
            'rules': framing.get('power_system', {}).get('rules', []),
        }
    
    save_json(LONGTERM_DIR / "world.json", longterm.get('world', {}))
    save_json(LONGTERM_DIR / "characters.json", longterm.get('characters', {}))
    save_json(LONGTERM_DIR / "plot_design.json", longterm.get('plot_design', {}))
    save_json(LONGTERM_DIR / "power_system.json", longterm.get('power_system_design', {}))
    print(f"  ✓ 长期记忆初始化: {len(longterm)} 个模块")


# ==================== 中期记忆（RAM）====================

def load_midterm(arc_number=None):
    """加载当前篇的中期记忆"""
    if arc_number:
        path = MIDTERM_DIR / f"arc_{arc_number}.json"
        if path.exists():
            return load_json(path)
    
    # 自动检测最新的篇
    arcs = sorted(MIDTERM_DIR.glob("arc_*.json"))
    if arcs:
        return load_json(arcs[-1])
    return {}

def save_midterm(data, arc_number):
    """保存中期记忆"""
    save_json(MIDTERM_DIR / f"arc_{arc_number}.json", data)

def init_midterm(arc_number=1):
    """初始化某篇的中期记忆"""
    data = {
        'arc_number': arc_number,
        'last_updated': datetime.now().isoformat(),
        'current_stage': 1,
        'active_characters': {},  # 当前篇活跃的角色状态
        'active_threads': [],     # 当前篇活跃的线索
        'pending_foreshadowing': [], # 待回收伏笔
        'tension_log': [],        # 张力记录
    }
    save_midterm(data, arc_number)
    return data


# ==================== 短期记忆（CPU缓存）====================

def load_shortterm(chapter_num):
    """加载某章的短期记忆"""
    path = SHORTTERM_DIR / f"ch{chapter_num:03d}.json"
    return load_json(path)

def save_shortterm(data, chapter_num):
    """保存短期记忆"""
    save_json(SHORTTERM_DIR / f"ch{chapter_num:03d}.json", data)

def create_shortterm(chapter_num):
    """创建某章的短期记忆上下文"""
    plan = None
    outline = load_json(ARC_OUTLINE)
    for arc in outline.get('arcs', []):
        for stage in arc.get('stages', []):
            cr = stage.get('chapter_range', [0, 0])
            if cr[0] <= chapter_num <= cr[1]:
                plans = stage.get('chapter_plans', []) or stage.get('detailed_chapters', [])
                for p in plans:
                    if p.get('ch') == chapter_num:
                        plan = p
                        break
    
    data = {
        'chapter': chapter_num,
        'created': datetime.now().isoformat(),
        'plan': plan,
        'writing_context': {
            'current_scene': None,
            'characters_on_stage': [],
            'unresolved_dialogue': [],
            'pending_decisions': [],
        },
        'notes': [],
    }
    save_shortterm(data, chapter_num)
    return data


# ==================== 懒加载 ====================

def lazy_load_context(chapter_num):
    """懒加载某章的完整上下文（按需加载，不一次性全读）"""
    context = {'chapter': chapter_num}
    
    # 1. 长期记忆 — 只加载必要的模块（不加载全部）
    world = load_json(LONGTERM_DIR / "world.json")
    context['power_system'] = world.get('power_system', {}) if world else {}
    
    # 2. 中期记忆 — 加载当前篇的活跃状态
    stage_info = get_arc_stage_for_chapter(chapter_num)
    if stage_info:
        mid = load_midterm(stage_info['arc'])
        if mid:
            context['active_characters'] = mid.get('active_characters', {})
            context['active_threads'] = mid.get('active_threads', [])
    
    # 3. 短期记忆 — 加载当前章的写作上下文
    short = load_shortterm(chapter_num)
    if not short:
        short = create_shortterm(chapter_num)
    context['plan'] = short.get('plan', {})
    context['writing_context'] = short.get('writing_context', {})
    
    # 4. 统计内存占用
    total_size = len(json.dumps(context, ensure_ascii=False))
    context['_memory_usage'] = f"{total_size/1024:.1f}KB"
    
    return context


def flush_shortterm(chapter_num):
    """写完一章后释放短期记忆（归档到中期）"""
    short = load_shortterm(chapter_num)
    if not short:
        return
    
    # 提取有用信息归档到中期
    stage_info = get_arc_stage_for_chapter(chapter_num)
    if stage_info:
        mid = load_midterm(stage_info['arc'])
        if not mid:
            mid = init_midterm(stage_info['arc'])
        
        # 更新活跃角色
        for char_name in short.get('writing_context', {}).get('characters_on_stage', []):
            if char_name not in mid.get('active_characters', {}):
                if 'active_characters' not in mid:
                    mid['active_characters'] = {}
                mid['active_characters'][char_name] = {'last_seen': chapter_num}
            else:
                mid['active_characters'][char_name]['last_seen'] = chapter_num
        
        # 更新张力日志
        plan = short.get('plan', {})
        tension = plan.get('tension_target', 5)
        if 'tension_log' not in mid:
            mid['tension_log'] = []
        mid['tension_log'].append({'chapter': chapter_num, 'tension': tension})
        mid['last_updated'] = datetime.now().isoformat()
        
        save_midterm(mid, stage_info['arc'])
    
    # 删除短期记忆文件
    path = SHORTTERM_DIR / f"ch{chapter_num:03d}.json"
    if path.exists():
        path.unlink()
        print(f"  ✓ 短期记忆释放: ch{chapter_num:03d}")


def compact_memory():
    """压缩/归档：将所有已完成的篇的中期记忆归档到长期"""
    # 列出所有中期记忆
    for mid_file in sorted(MIDTERM_DIR.glob("arc_*.json")):
        mid = load_json(mid_file)
        if not mid:
            continue
        
        # 检查该篇是否已完成（所有章节都已写）
        arc_num = mid.get('arc_number', 0)
        outline = load_json(ARC_OUTLINE)
        all_written = True
        for arc in outline.get('arcs', []):
            if arc.get('arc_number') == arc_num:
                for stage in arc.get('stages', []):
                    cr = stage.get('chapter_range', [0, 0])
                    for ch in range(cr[0], cr[1]+1):
                        if not (CHAPTERS_DIR / f"ch{ch:03d}.nwd").exists():
                            all_written = False
                            break
                break
        
        if all_written:
            # 归档到长期
            archive_path = LONGTERM_DIR / f"arc_{arc_num}_archive.json"
            save_json(archive_path, mid)
            # 删除中期
            mid_file.unlink()
            print(f"  ✓ 篇 {arc_num} 已完成，中期记忆已归档到长期")


def show_status():
    """查看各层记忆状态"""
    print(f"\n{'='*55}")
    print(f"  三层记忆系统状态")
    print(f"{'='*55}")
    
    # 长期
    long_files = list(LONGTERM_DIR.glob("*.json"))
    long_size = sum(f.stat().st_size for f in long_files)
    print(f"\n  📦 长期记忆 (SSD): {len(long_files)} 文件, {long_size/1024:.1f}KB")
    for f in sorted(long_files):
        print(f"    {f.name}: {f.stat().st_size/1024:.1f}KB")
    
    # 中期
    mid_files = list(MIDTERM_DIR.glob("*.json"))
    mid_size = sum(f.stat().st_size for f in mid_files)
    print(f"\n  📋 中期记忆 (RAM): {len(mid_files)} 文件, {mid_size/1024:.1f}KB")
    for f in sorted(mid_files):
        data = load_json(f)
        chars = len(data.get('active_characters', {})) if data else 0
        print(f"    {f.name}: 活跃角色{chars}个")
    
    # 短期
    short_files = list(SHORTTERM_DIR.glob("*.json"))
    short_size = sum(f.stat().st_size for f in short_files)
    print(f"\n  ⚡ 短期记忆 (CPU): {len(short_files)} 文件, {short_size/1024:.1f}KB")
    for f in sorted(short_files):
        print(f"    {f.name}")
    
    total = long_size + mid_size + short_size
    print(f"\n  💾 总记忆占用: {total/1024:.1f}KB")
    print(f"  📊 层级占比: 长期{long_size/total*100:.0f}% | 中期{mid_size/total*100:.0f}% | 短期{short_size/total*100:.0f}%")


# ==================== 主入口 ====================

if __name__ == '__main__':
    if len(sys.argv) < 2:
        show_status()
    elif sys.argv[1] == '--init':
        init_longterm()
        for i in range(1, 5):
            init_midterm(i)
        print("  ✓ 三层记忆系统初始化完成")
    elif sys.argv[1] == '--load' and len(sys.argv) > 2:
        ctx = lazy_load_context(int(sys.argv[2]))
        print(f"  ✓ 上下文已加载: {ctx.get('_memory_usage', '?')}")
        print(f"  包含: 力量体系+{len(ctx.get('active_characters',{}))}个角色+当前章规划")
    elif sys.argv[1] == '--flush' and len(sys.argv) > 2:
        flush_shortterm(int(sys.argv[2]))
        print(f"  ✓ 短期记忆已释放")
    elif sys.argv[1] == '--compact':
        compact_memory()
        print(f"  ✓ 记忆压缩完成")
    elif sys.argv[1] == '--status':
        show_status()
    else:
        show_status()

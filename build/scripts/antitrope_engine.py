#!/usr/bin/env python3
"""
antitrope_engine.py — 反套路诊断引擎

评估当前规划的"套路化"程度，并提出反套路改造建议。
在写作工作台中集成，提醒作者什么时候落入了可预测的模式。

套路 = 确定性的情绪满足 → 反套路 = 打破可预测性

检测维度:
1. 节奏规整度 — 高潮/低谷的间隔是否太均匀
2. 钩子多样性 — 是否反复使用同类型钩子
3. 冲突同质化 — 冲突类型是否单一
4. 情绪可预测性 — 情绪曲线是否过于规律
5. 伏笔分布 — 伏笔间隔是否过于整齐
6. 人物弧线 — 角色成长线是否可预测

用法:
    python antitrope_engine.py ch001.nwd    分析单章套路化程度
    python antitrope_engine.py --plan        分析全书规划的套路化程度
    python antitrope_engine.py --suggest     生成反套路改造建议
"""

import json, os, re, sys, math
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).parent.parent
CHAPTERS_DIR = BASE_DIR / "content" / "chapters"
ARC_OUTLINE = BASE_DIR / "pages" / "arc-outline.json"
PLOT_THREADS = BASE_DIR / "pages" / "plot-threads.json"
FRAMING = BASE_DIR / "pages" / "framing.json"

# ==================== 反套路诊断 ====================

def load_json(path):
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def diagnose_plan_routine():
    """诊断全书规划的套路化程度"""
    outline = load_json(ARC_OUTLINE)
    threads = load_json(PLOT_THREADS)
    framing = load_json(FRAMING)
    
    issues = []
    
    # 1. 检查高潮间隔是否过于均匀
    if 'arcs' in outline:
        climaxes = []
        for arc in outline['arcs']:
            for stage in arc.get('stages', []):
                c = stage.get('climax_chapter')
                if c:
                    climaxes.append(c)
        
        if len(climaxes) >= 4:
            gaps = [climaxes[i+1] - climaxes[i] for i in range(len(climaxes)-1)]
            avg_gap = sum(gaps) / len(gaps)
            variance = sum((g - avg_gap)**2 for g in gaps) / len(gaps)
            
            if variance < 500:  # 间隔太均匀
                issues.append({
                    "level": "WARNING",
                    "category": "predictable_rhythm",
                    "detail": f"高潮间隔过于均匀 (平均{avg_gap:.0f}章, 方差{variance:.0f})",
                    "suggestion": "在 ch100-200 之间加入一个'假高潮'后迅速回落，打破读者的节奏预期",
                    "severity": 8,
                })
    
    # 2. 检查主线/支线比例
    if threads and 'threads' in threads:
        types = {}
        for t in threads['threads']:
            tp = t.get('type', 'side')
            types[tp] = types.get(tp, 0) + 1
        
        if types.get('main', 0) > types.get('side', 0) * 1.5:
            issues.append({
                "level": "INFO",
                "category": "imbalanced_threads",
                "detail": f"主线({types.get('main',0)})远多于支线({types.get('side',0)})，叙事层次单一",
                "suggestion": "增加2-3条'烟雾弹'支线——看起来像主线的假线索，在中途揭示真相",
                "severity": 5,
            })
        
        # 检查伏笔回收间隔
        for t in threads['threads']:
            hint = t.get('first_hint_chapter', 0)
            reveal = t.get('revelation_chapter', 0)
            closure = t.get('closure_chapter', 0)
            if reveal - hint > 800 and closure - reveal > 400:
                issues.append({
                    "level": "INFO",
                    "category": "long_tension_arc",
                    "detail": f"线索'{t['name']}'从埋坑(ch{hint})到揭晓(ch{reveal})间隔{reveal-hint}章，中间缺乏'假回收'",
                    "suggestion": f"在 ch{(hint+reveal)//2} 加入一次'假揭晓'——让读者以为猜到了真相，然后下一章推翻",
                    "severity": 6,
                })
    
    # 3. 检查力量体系是否过于线性
    if framing and 'power_system' in framing:
        levels = framing['power_system'].get('levels', [])
        if len(levels) >= 6:
            issues.append({
                "level": "NOTE",
                "category": "linear_power_system",
                "detail": f"境界体系{len(levels)}级，每次突破都是线性提升",
                "suggestion": "在第3篇中期加入一次'修为暴跌'事件——让主角从元婴跌回金丹，重新爬升，打破'只升不降'的套路",
                "severity": 7,
            })
    
    # 4. 检查情感曲线是否可预测
    if 'arcs' in outline:
        emotions_seen = set()
        for arc in outline['arcs']:
            for stage in arc.get('stages', []):
                emo = stage.get('arc_emotion', {})
                start = emo.get('start', '')
                end = emo.get('end', '')
                emotions_seen.add(start)
                emotions_seen.add(end)
        
        common_patterns = [
            ('迷茫', '坚定'), ('谨慎', '自信'), ('恐惧', '掌控'),
            ('压抑', '爆发'), ('孤独', '超然'),
        ]
        matches = sum(1 for s, e in common_patterns if s in str(emotions_seen) and e in str(emotions_seen))
        if matches >= 3:
            issues.append({
                "level": "WARNING",
                "category": "predictable_emotion",
                "detail": f"情绪弧线过于典型（匹配{matches}个常见模式），可以在中间加入'情绪反转'",
                "suggestion": "在第2篇结尾让主角遭遇'信念崩塌'——发现一直坚持的苟道原则让自己失去了重要的东西",
                "severity": 7,
            })
    
    return issues


def diagnose_chapter_routine(chapter_num):
    """分析单章的套路化程度"""
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if not path.exists():
        return {'error': '章节不存在'}
    
    text = path.read_text(encoding='utf-8')
    body = ''
    meta_end = text.find('[Body]')
    if meta_end >= 0:
        body = text[meta_end+6:].strip()
    
    issues = []
    
    if not body or len(body) < 200:
        return {'chapter': chapter_num, 'issues': [{'level':'INFO','category':'empty','detail':'正文为空'}]}
    
    # 1. 检查是否"穿越醒来的"套路开场
    first_200 = body[:200]
    routine_openings = [
        (r'(头痛|惊醒|睁开眼|醒来)', '穿越苏醒开场'),
        (r'(系统|面板|金手指)', '系统流直接亮相'),
        (r'(怎么回事|这是哪|我在哪)', '三连问开场'),
    ]
    for pat, name in routine_openings:
        if re.search(pat, first_200):
            issues.append({
                "level": "WARNING" if name == '穿越苏醒开场' else "INFO",
                "category": "routine_opening",
                "detail": f"'{name}'——这是网文最常用的开场方式",
                "suggestion": "改为从'冲突中间'切入，而不是从'意识恢复'开始。例如：'剑锋离咽喉只有三寸。陈长生甚至能闻到对方剑上的血腥味。'",
                "severity": 7 if name == '穿越苏醒开场' else 4,
            })
            break
    
    # 2. 检查"突破升级"的描写密度
    breakthrough_count = len(re.findall(r'突破[了到]|晋升|进阶|达到.*[层期境]', body))
    if breakthrough_count > 3:
        issues.append({
            "level": "INFO",
            "category": "too_many_breakthroughs",
            "detail": f"本章出现{breakthrough_count}次突破/升级描写",
            "suggestion": "减少到1次，用'侧面描写'代替直接叙述。例如：通过对手的反应暗示主角变强了",
            "severity": 4,
        })
    
    # 3. 检查"震惊全场"类描写
    shock_count = len(re.findall(r'震惊|不可置信|目瞪口呆|倒吸[一]?口[凉]?气|全场[寂安]静', body))
    if shock_count > 2:
        issues.append({
            "level": "NOTE",
            "category": "shock_overuse",
            "detail": f"本章出现{shock_count}次'震惊'类描写",
            "suggestion": "用'反预期'代替'震惊'——让旁观者的反应是'不过如此'，然后主角的真正实力在更隐蔽的场合展现",
            "severity": 3,
        })
    
    # 4. 检查段落长度是否过于均匀（AI写作特征）
    paragraphs = [p for p in body.split('\n\n') if len(p.strip()) > 20]
    if paragraphs:
        lengths = [len(p) for p in paragraphs]
        avg = sum(lengths) / len(lengths)
        variance = sum((l - avg)**2 for l in lengths) / len(lengths)
        std = math.sqrt(variance)
        # AI生成的段落往往长度均匀，std/avg 比例偏低
        ratio = std / avg if avg > 0 else 0
        if ratio < 0.3 and len(paragraphs) > 5:
            issues.append({
                "level": "WARNING",
                "category": "ai_uniform_paragraphs",
                "detail": f"段落长度过于均匀 (std/avg={ratio:.2f})，这是AI生成文本的典型特征",
                "suggestion": "人工混入3-5个超短段（1-2字）和1-2个超长段（500字+），打破长度规律",
                "severity": 6,
            })
    
    return {'chapter': chapter_num, 'issues': issues}


def generate_antitrope_suggestions():
    """生成全书的反套路改造建议"""
    plan_issues = diagnose_plan_routine()
    
    # 扫描前20章
    chapter_issues = {}
    for ch in range(1, 21):
        r = diagnose_chapter_routine(ch)
        if r and 'error' not in r and r.get('issues'):
            chapter_issues[ch] = r['issues']
    
    print(f"\n{'='*55}")
    print(f"  反套路诊断报告")
    print(f"{'='*55}")
    
    print(f"\n【全书规划级问题】")
    if plan_issues:
        for issue in plan_issues:
            level_icon = {'WARNING':'🔴','INFO':'🟡','NOTE':'🟢'}.get(issue['level'],'⚪')
            print(f"  {level_icon} [{issue['category']}] {issue['detail']}")
            print(f"     → {issue['suggestion']}")
    else:
        print("  ✅ 未发现明显套路化问题")
    
    print(f"\n【章节级问题（前20章）】")
    for ch, issues in sorted(chapter_issues.items()):
        severe = [i for i in issues if i.get('severity', 0) >= 6]
        if severe:
            print(f"  📖 ch{ch:03d}: {len(severe)}个严重问题")
            for s in severe[:2]:
                print(f"    {s['detail']}")
                print(f"    → {s['suggestion']}")
    
    # 全局反套路建议
    print(f"\n【反套路改造建议（基于oh-story-claudecode方法论）】")
    print(f"""
  1. 逆情绪曲线 — 在第2篇中段设计一次"信念崩塌"
     主角发现"苟道"的代价是失去了某个重要之人/物
     读者预期：主角会一直苟下去 → 实际：他不得不挺身而出

  2. 假高潮 — 在ch380设置一次"伪·最终Boss" 
     读者以为这是篇末Boss → 实际只用了30章就解决了
     真正的Boss在ch420才浮出水面

  3. 实力暴跌 — 第3篇开头让主角因某个意外跌回金丹
     逆"只升不降"的套路，制造真正的生存危机
     重新爬升的过程反而可以加速（已掌握经验）

  4. 伏笔反转型 — 在ch200揭示"枯木老人的真实身份"
     但随后在ch350揭示"这个身份是假的"——他其实是另有图谋
     让读者两次意外

  5. 视角交替 — 在某些章节切换到配角视角
     展示"主角不知道的信息"，让读者产生信息差焦虑
     例：ch89 切换到反派的视角，展示他针对主角的阴谋
""")
    
    return {'plan': plan_issues, 'chapters': chapter_issues}


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--plan':
        issues = diagnose_plan_routine()
        for i in issues:
            print(f"[{i['level']}] {i['detail']}")
            print(f"  → {i['suggestion']}")
    elif len(sys.argv) > 1 and sys.argv[1] == '--suggest':
        generate_antitrope_suggestions()
    elif len(sys.argv) > 1:
        ch = int(re.search(r'\d+', sys.argv[1]).group()) if re.search(r'\d+', sys.argv[1]) else 1
        r = diagnose_chapter_routine(ch)
        if r and 'issues' in r:
            print(f"\n反套路分析 — ch{ch:03d}")
            for i in r['issues']:
                print(f"  [{i['level']}] {i['detail']}")
                print(f"  → {i['suggestion']}")
    else:
        generate_antitrope_suggestions()

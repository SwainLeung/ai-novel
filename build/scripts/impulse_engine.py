#!/usr/bin/env python3
"""
冲动检测引擎 — 分析章节的"阅读冲动"质量

集成到审稿流程中，检测每章的：
1. 开头吸引力（前20%是否足够吸引人）
2. 爽点密度（每章至少1个爽点）
3. 结尾钩子强度（13种钩子类型匹配）
4. 冲突密度（每章冲突或转折的数量）
5. 节奏评分（紧张与舒缓交替是否合理）

用法:
    python impulse_engine.py ch001.nwd         # 分析单章
    python impulse_engine.py --all              # 分析全部已有章节
    python impulse_engine.py --dashboard        # 读取冲动度看板数据
"""

import json, os, re, sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).parent.parent
CHAPTERS_DIR = BASE_DIR / "content" / "chapters"

# ==================== 13种结尾钩子类型 ====================

HOOK_TYPES = [
    {"id": "cliffhanger", "name": "悬念断裂", "patterns": [
        r'突然', r'就在[这那]时', r'万万没想到', r'只听[见到]',
        r'一道[黑白金红紫青]光', r'剧烈[的]?震动', r'一声[巨惨惊]叫',
        r'门[被]?[推敲撞打踢]开', r'一个[熟悉陌生意想不到]的[身影声音]',
        r'瞳孔[骤然]?[一]?[收缩放大]',
    ], "weight": 10},
    {"id": "revelation", "name": "信息揭晓", "patterns": [
        r'原来[如此是这样]', r'真相[竟然是]', r'他终于[明白知道意识到]',
        r'这[一切]?[背后]?[竟然]?', r'难道[说]?', r'怎么会[这样]',
    ], "weight": 8},
    {"id": "threat", "name": "新威胁降临", "patterns": [
        r'危险[！!]', r'有[人]?[在]?靠近', r'追兵[已]?至',
        r'一股[强大恐怖]?的[气息气势威压]', r'杀意', r'危机',
    ], "weight": 9},
    {"id": "question", "name": "悬念提问", "patterns": [
        r'接下来[该会]?怎么办', r'等待[着]?[他]?的[将会]?是[什么]',
        r'前路[未卜迷茫]', r'未知的[冒险挑战命运]', r'究竟[能不能能否]',
    ], "weight": 7},
    {"id": "time_pressure", "name": "时间紧迫", "patterns": [
        r'时间[不多了所剩无几紧迫]', r'只剩[下]?\d+[天小时刻分秒]',
        r'倒计时', r'来不及[了]?', r'必须[尽快立刻马上]',
    ], "weight": 8},
    {"id": "transformation", "name": "变化/突破", "patterns": [
        r'突破[了到]', r'晋升[为到]', r'觉[醒]?[了]?',
        r'体内[的]?[力量灵力真气]?[开始]?[涌动沸腾暴涨]',
        r'进阶', r'蜕变',
    ], "weight": 7},
    {"id": "secret", "name": "秘密泄露", "patterns": [
        r'秘密[被]?[发现揭露暴露]', r'隐藏[的]?[身份实力]',
        r'不为人知[的]?', r'揭[开晓]?', r'真面目',
    ], "weight": 9},
    {"id": "loss", "name": "失去/危机", "patterns": [
        r'失去[了]?', r'消失[了]?', r'陨落[了]?',
        r'毁[灭掉]?', r'破碎[了]?', r'死亡',
    ], "weight": 8},
    {"id": "choice", "name": "艰难抉择", "patterns": [
        r'选择', r'抉择', r'决定[着]?', r'取舍',
        r'必须[做出]?[一]?个[决定选择]',
    ], "weight": 6},
    {"id": "discovery", "name": "发现/宝藏", "patterns": [
        r'发现[了]?', r'找到[了]?', r'获得[了]?',
        r'宝物', r'秘籍', r'传承', r'遗迹',
    ], "weight": 7},
    {"id": "betrayal", "name": "背叛/反转", "patterns": [
        r'背叛', r'出卖', r'背后[的]?[一刀]', r'原来[是]?你',
        r'阴谋', r'陷阱',
    ], "weight": 9},
    {"id": "emotional", "name": "情感冲击", "patterns": [
        r'泪水', r'拥抱', r'告白', r'离别',
        r'再也不[能会]?', r'最后[一]?次',
    ], "weight": 6},
    {"id": "foreshadow", "name": "伏笔埋设", "patterns": [
        r'似乎[预示着]?', r'隐隐[感觉感到觉得]', r'不详[的]?预感',
        r'有什么[东西事情]?[即正]?将[发生来临]',
        r'命运的[齿轮轮盘]',
    ], "weight": 5},
]

# ==================== 爽点类型 ====================

PLEASURE_POINTS = [
    {"id": "face_slapping", "name": "打脸", "patterns": [r'打脸', r'震惊[全场众人]', r'哑口无言', r'目瞪口呆']},
    {"id": "level_up", "name": "升级", "patterns": [r'突破[了到]', r'晋升', r'进阶', r'达到.*[层期境]']},
    {"id": "treasure", "name": "获得宝物", "patterns": [r'获得', r'捡到', r'夺取', r'收获', r'得到[了]?[至宝秘宝]']},
    {"id": "revenge", "name": "复仇", "patterns": [r'报仇', r'雪恨', r'终于[等到]?[这]?一[天刻]', r'血债']},
    {"id": "reveal", "name": "身份揭晓", "patterns": [r'原来[他就是]', r'真[实]?身份', r'隐藏[的]?实力']},
    {"id": "showdown", "name": "对决高潮", "patterns": [r'决斗', r'对战', r'一[战击]', r'分出[胜负高下]']},
    {"id": "rescue", "name": "救援/守护", "patterns": [r'救[下出]', r'守护', r'保护', r'挡在[了]?[前]?']},
    {"id": "insight", "name": "顿悟", "patterns": [r'顿悟', r'明悟', r'恍然大悟', r'终于[明白理解]']},
]


def parse_nwd(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()
    sections = {}
    current = None; buf = []
    for line in text.split('\n'):
        m = re.match(r'^\[(\w+)\]$', line.strip())
        if m:
            if current: sections[current] = '\n'.join(buf).strip()
            current = m.group(1); buf = []
        elif current: buf.append(line)
    if current: sections[current] = '\n'.join(buf).strip()
    meta = {}
    if 'ChapterMeta' in sections:
        for line in sections['ChapterMeta'].split('\n'):
            if ':' in line:
                k, v = line.split(':', 1)
                meta[k.strip()] = v.strip()
    body = sections.get('Body', '')
    return {'title': sections.get('Title','').strip(), 'meta': meta, 'body': body}


def analyze_hook(body):
    """分析结尾钩子 — 检查正文最后500字"""
    tail = body[-500:] if len(body) > 500 else body
    # 也检查全文的钩子模式
    found_hooks = []
    for ht in HOOK_TYPES:
        for pat in ht['patterns']:
            m = re.search(pat, tail)
            if m:
                found_hooks.append({'type': ht['name'], 'match': m.group(), 'weight': ht['weight']})
                break
    # 如果没有在句尾找到，放宽到全文最后300字检查
    if not found_hooks:
        relaxed = body[-300:] if len(body) > 300 else body
        for ht in HOOK_TYPES:
            for pat in ht['patterns']:
                if re.search(pat, relaxed):
                    found_hooks.append({'type': ht['name'], 'match': '（匹配）', 'weight': ht['weight'] // 2})
                    break
    # 计算钩子强度
    hook_score = sum(h['weight'] for h in found_hooks[:3])
    hook_level = "strong" if hook_score >= 20 else "medium" if hook_score >= 10 else "weak" if found_hooks else "none"
    return {'found': found_hooks, 'score': hook_score, 'level': hook_level}


def analyze_opening(body):
    """分析开头吸引力 — 前20%的内容"""
    head_len = max(len(body) // 5, 500)  # 至少500字
    head = body[:head_len]
    
    # 检查冲突开场
    conflict_patterns = [r'突然', r'为什么', r'难道', r'究竟', r'怎么[会可能]',
                         r'杀', r'死', r'危[险机]', r'逃', r'追', r'怒',
                         r'惊', r'震[惊撼]', r'不可置信']
    conflict_count = sum(1 for p in conflict_patterns if re.search(p, head[:200]))
    
    # 检查前200字内是否有行动/对话
    has_dialogue = bool(re.search(r'"[^"]{2,30}"', head[:200]))
    has_action = bool(re.search(r'[跑跳飞冲杀逃追打]', head[:100]))
    
    # 吸引力评分
    score = 0
    if has_dialogue: score += 20
    if has_action: score += 15
    if conflict_count >= 2: score += 25
    elif conflict_count >= 1: score += 10
    if re.search(r'[为什么怎么会难道究竟]', head[:100]): score += 20
    
    level = "strong" if score >= 50 else "medium" if score >= 30 else "weak"
    return {'score': score, 'level': level, 'has_dialogue': has_dialogue,
            'has_action': has_action, 'conflict_signals': conflict_count}


def analyze_pleasure_points(body):
    """检测爽点"""
    found = []
    for pp in PLEASURE_POINTS:
        for pat in pp['patterns']:
            if re.search(pat, body):
                found.append(pp['name'])
                break
    count = len(found)
    level = "rich" if count >= 3 else "normal" if count >= 1 else "poor"
    return {'count': count, 'types': found, 'level': level}


def analyze_tension_rhythm(body):
    """分析节奏 — 段落长度变化代表紧张度变化"""
    paragraphs = [p for p in body.split('\n\n') if len(p.strip()) > 10]
    if len(paragraphs) < 3:
        return {'score': 50, 'level': 'flat', 'variation': 0}
    
    lengths = [len(p) for p in paragraphs]
    avg = sum(lengths) / len(lengths)
    variance = sum((l - avg) ** 2 for l in lengths) / len(lengths)
    std_dev = variance ** 0.5
    
    # 好的节奏：长短交替
    ratio = std_dev / max(avg, 1)
    score = min(100, ratio * 200)
    
    level = "dynamic" if ratio > 0.5 else "moderate" if ratio > 0.25 else "flat"
    return {'score': round(score), 'level': level, 'variation': round(ratio, 2),
            'paragraphs': len(paragraphs)}


def analyze_conflict_density(body):
    """检测冲突密度"""
    conflict_signals = [
        r'[战斗杀拼刺斩]', r'[争吵辩论反驳质问]', r'[危机险难]',
        r'[威胁压迫逼]', r'[绝境困]'
    ]
    # 每500字检测
    total_conflicts = 0
    for cs in conflict_signals:
        total_conflicts += len(re.findall(cs, body))
    
    num_chunks = max(len(body) / 500, 1)
    density = round(total_conflicts / num_chunks, 1)
    
    level = "intense" if density >= 3 else "moderate" if density >= 1.5 else "slow"
    return {'density': density, 'total': total_conflicts, 'level': level}


def impulse_report_file(chapter_num):
    """生成单章的冲动度报告"""
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if not path.exists():
        return {'error': f'ch{chapter_num:03d} 不存在'}
    
    chapter = parse_nwd(path)
    body = chapter['body']
    cn = len(re.findall(r'[\u4e00-\u9fff]', body))
    
    hook = analyze_hook(body)
    opening = analyze_opening(body)
    pleasure = analyze_pleasure_points(body)
    rhythm = analyze_tension_rhythm(body)
    conflict = analyze_conflict_density(body)
    
    # 综合冲动度评分
    weights = {'hook': 0.30, 'opening': 0.25, 'pleasure': 0.20, 'rhythm': 0.10, 'conflict': 0.15}
    scores = {
        'hook': 20 if hook['level'] == 'strong' else 10 if hook['level'] == 'medium' else 0,
        'opening': 20 if opening['level'] == 'strong' else 10,
        'pleasure': 20 if pleasure['level'] == 'rich' else 10 if pleasure['level'] == 'normal' else 0,
        'rhythm': 15 if rhythm['level'] == 'dynamic' else 8,
        'conflict': 25 if conflict['level'] == 'intense' else 15 if conflict['level'] == 'moderate' else 5,
    }
    total = sum(scores.values())
    
    return {
        'chapter': chapter_num,
        'title': chapter['title'],
        'cn_chars': cn,
        'impulse_score': total,
        'hook': hook,
        'opening': opening,
        'pleasure': pleasure,
        'rhythm': rhythm,
        'conflict': conflict,
    }


def impulse_report_all():
    """分析全部已有章节"""
    results = []
    for nwd in sorted(CHAPTERS_DIR.glob('ch*.nwd')):
        ch = int(nwd.stem.replace('ch',''))
        r = impulse_report_file(ch)
        if r and 'error' not in r:
            results.append(r)
    return results


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--all':
        reports = impulse_report_all()
        scores = [r['impulse_score'] for r in reports if r]
        avg = sum(scores) / len(scores) if scores else 0
        print(f"\n分析 {len(reports)} 章")
        print(f"平均冲动度: {avg:.0f}/100")
        low = [r for r in reports if r['impulse_score'] < 40]
        if low:
            print(f"\n低冲动章节 ({len(low)}章):")
            for r in low[:10]:
                print(f"  ch{r['chapter']:03d} ({r['title'][:12]}): {r['impulse_score']}分")
        print(f"\n钩子分布:")
        hooks = {}
        for r in reports:
            for h in r['hook'].get('found', []):
                hooks[h['type']] = hooks.get(h['type'], 0) + 1
        for ht, cnt in sorted(hooks.items(), key=lambda x: -x[1]):
            print(f"  {ht}: {cnt}次")
    elif len(sys.argv) > 1:
        ch = int(re.search(r'\d+', sys.argv[1]).group()) if re.search(r'\d+', sys.argv[1]) else 1
        r = impulse_report_file(ch)
        if r and 'error' not in r:
            print(f"\n{'='*50}")
            print(f"  冲动度报告 — ch{r['chapter']:03d} {r['title']}")
            print(f"{'='*50}")
            print(f"  综合评分: {r['impulse_score']}/100")
            print(f"  ────────")
            print(f"  开头吸引力: {r['opening']['score']}分 ({r['opening']['level']})")
            print(f"  爽点密度: {r['pleasure']['count']}个 ({r['pleasure']['level']})")
            if r['pleasure']['types']:
                print(f"  爽点类型: {', '.join(r['pleasure']['types'])}")
            print(f"  结尾钩子: {r['hook']['score']}分 ({r['hook']['level']})")
            if r['hook']['found']:
                for h in r['hook']['found']:
                    print(f"    → {h['type']} ({h['match']})")
            print(f"  节奏: {r['rhythm']['level']} (变化率: {r['rhythm']['variation']})")
            print(f"  冲突密度: {r['conflict']['density']}/500字 ({r['conflict']['level']})")
    else:
        print("用法: python impulse_engine.py ch001.nwd | --all | --dashboard")

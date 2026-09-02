#!/usr/bin/env python3
"""
dashboard_server.py — Web 仪表盘后端 v2（含伏笔管理+发布管线+文件同步）
双击 start_dashboard.bat 即可启动，浏览器自动打开 http://127.0.0.1:8765

API:
  GET/POST /api/threads          — 线索/伏笔管理
  POST /api/publish/{n}          — 一站式发布（审核→同步→导出）
  GET  /api/sync-status          — 检测未同步章节
  POST /api/sync/{n}             — 手动同步单章
  POST /api/sync-all             — 同步全部未同步章节
  GET  /api/publish-dashboard    — 发布状态看板
  + 原有所有 API
"""
import json, os, re, sys, subprocess, urllib.request, urllib.error, webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

# ═══════════════════════════════════════
# 统一数据模型
# ═══════════════════════════════════════
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from noveldb import NovelDB
_db = NovelDB()

# 冲动引擎 — 直接内联，避免跨文件依赖
_HOOK_TYPES = [
    {"id":"cliffhanger","name":"悬念断裂","patterns":[r'突然',r'就在[这那]时',r'万万没想到',r'只听[见到]',r'一道[黑白金红紫青]光',r'剧烈[的]?震动',r'一声[巨惨惊]叫',r'门[被]?[推敲撞打踢]开',r'一个[熟悉陌生意想不到]的[身影声音]',r'瞳孔[骤然]?[一]?[收缩放大]'],"weight":10},
    {"id":"revelation","name":"信息揭晓","patterns":[r'原来[如此是这样]',r'真相[竟然是]',r'他终于[明白知道意识到]',r'这[一切]?[背后]?[竟然]?',r'难道[说]?',r'怎么会[这样]'],"weight":8},
    {"id":"threat","name":"新威胁降临","patterns":[r'危险[！!]',r'有[人]?[在]?靠近',r'追兵[已]?至',r'一股[强大恐怖]?的[气息气势威压]',r'杀意',r'危机'],"weight":9},
    {"id":"question","name":"悬念提问","patterns":[r'接下来[该会]?怎么办',r'等待[着]?[他]?的[将会]?是[什么]',r'前路[未卜迷茫]',r'未知的[冒险挑战命运]',r'究竟[能不能能否]'],"weight":7},
    {"id":"time_pressure","name":"时间紧迫","patterns":[r'时间[不多了所剩无几紧迫]',r'只剩[下]?\d+[天小时刻分秒]',r'倒计时',r'来不及[了]?',r'必须[尽快立刻马上]'],"weight":8},
    {"id":"transformation","name":"变化/突破","patterns":[r'突破[了到]',r'晋升[为到]',r'觉[醒]?[了]?',r'体内[的]?[力量灵力真气]?[开始]?[涌动沸腾暴涨]',r'进阶',r'蜕变'],"weight":7},
    {"id":"secret","name":"秘密泄露","patterns":[r'秘密[被]?[发现揭露暴露]',r'隐藏[的]?[身份实力]',r'不为人知[的]?',r'揭[开晓]?',r'真面目'],"weight":9},
    {"id":"loss","name":"失去/危机","patterns":[r'失去[了]?',r'消失[了]?',r'陨落[了]?',r'毁[灭掉]?',r'破碎[了]?',r'死亡'],"weight":8},
    {"id":"choice","name":"艰难抉择","patterns":[r'选择',r'抉择',r'决定[着]?',r'取舍',r'必须[做出]?[一]?个[决定选择]'],"weight":6},
    {"id":"discovery","name":"发现/宝藏","patterns":[r'发现[了]?',r'找到[了]?',r'获得[了]?',r'宝物',r'秘籍',r'传承',r'遗迹'],"weight":7},
    {"id":"betrayal","name":"背叛/反转","patterns":[r'背叛',r'出卖',r'背后[的]?[一刀]',r'原来[是]?你',r'阴谋',r'陷阱'],"weight":9},
    {"id":"emotional","name":"情感冲击","patterns":[r'泪水',r'拥抱',r'告白',r'离别',r'再也不[能会]?',r'最后[一]?次'],"weight":6},
    {"id":"foreshadow","name":"伏笔埋设","patterns":[r'似乎[预示着]?',r'隐隐[感觉感到觉得]',r'不详[的]?预感',r'有什么[东西事情]?[即正]?将[发生来临]',r'命运的[齿轮轮盘]'],"weight":5},
]
_PLEASURE_PATTERNS = [
    ("face_slapping","打脸",[r'打脸',r'震惊[全场众人]',r'哑口无言',r'目瞪口呆']),
    ("level_up","升级",[r'突破[了到]',r'晋升',r'进阶',r'达到.*[层期境]']),
    ("treasure","获得宝物",[r'获得',r'捡到',r'夺取',r'收获',r'得到[了]?[至宝秘宝]']),
    ("revenge","复仇",[r'报仇',r'雪恨',r'终于[等到]?[这]?一[天刻]',r'血债']),
    ("reveal","身份揭晓",[r'原来[他就是]',r'真[实]?身份',r'隐藏[的]?实力']),
    ("showdown","对决高潮",[r'决斗',r'对战',r'一[战击]',r'分出[胜负高下]']),
    ("rescue","救援/守护",[r'救[下出]',r'守护',r'保护',r'挡在[了]?[前]?']),
    ("insight","顿悟",[r'顿悟',r'明悟',r'恍然大悟',r'终于[明白理解]']),
]

def analyze_impulse(body):
    """冲动度综合检测"""
    if not body or len(body) < 100:
        return {'impulse_score': 0, 'error': '正文太短'}
    # 钩子检测
    tail = body[-500:] if len(body)>500 else body
    found_hooks = []
    for ht in _HOOK_TYPES:
        for pat in ht['patterns']:
            if re.search(pat, tail):
                found_hooks.append({'type':ht['name'],'match':re.search(pat,tail).group(),'weight':ht['weight']})
                break
    if not found_hooks:
        relaxed = body[-300:] if len(body)>300 else body
        for ht in _HOOK_TYPES:
            for pat in ht['patterns']:
                if re.search(pat, relaxed):
                    found_hooks.append({'type':ht['name'],'match':'','weight':ht['weight']//2})
                    break
    hook_score = sum(h['weight'] for h in found_hooks[:3])
    hook_level = "strong" if hook_score>=20 else "medium" if hook_score>=10 else "weak" if found_hooks else "none"
    # 开头检测
    head = body[:max(len(body)//5,500)]
    head_conflict = sum(1 for p in [r'突然',r'为什么',r'难道',r'怎么[会可能]',r'杀',r'死',r'危[险机]',r'惊',r'震'] if re.search(p,head[:200]))
    has_dialogue = bool(re.search(r'"[^"]{2,30}"',head[:200]))
    has_action = bool(re.search(r'[跑跳飞冲杀逃追打]',head[:100]))
    opening_score = (20 if has_dialogue else 0)+(15 if has_action else 0)+(25 if head_conflict>=2 else 10 if head_conflict>=1 else 0)+(20 if re.search(r'[为什么怎么会难道究竟]',head[:100]) else 0)
    opening_level = "strong" if opening_score>=50 else "medium" if opening_score>=30 else "weak"
    # 爽点检测
    found_pleasure = []
    for pid,pname,ppats in _PLEASURE_PATTERNS:
        for pat in ppats:
            if re.search(pat, body):
                found_pleasure.append(pname)
                break
    pleasure_level = "rich" if len(found_pleasure)>=3 else "normal" if len(found_pleasure)>=1 else "poor"
    # 节奏检测
    paragraphs = [p for p in body.split('\n\n') if len(p.strip())>10]
    if len(paragraphs)>=3:
        lengths=[len(p) for p in paragraphs]
        avg=sum(lengths)/len(lengths)
        std=(sum((l-avg)**2 for l in lengths)/len(lengths))**0.5
        ratio=std/max(avg,1)
        rhythm_level = "dynamic" if ratio>0.5 else "moderate" if ratio>0.25 else "flat"
    else:
        rhythm_level = "flat"
    # 冲突密度
    total_conflicts = sum(len(re.findall(cs,body)) for cs in [r'[战斗杀拼刺斩]',r'[争吵辩论反驳质问]',r'[危机险难]',r'[威胁压迫逼]',r'[绝境困]'])
    density = round(total_conflicts/max(len(body)/500,1),1)
    conflict_level = "intense" if density>=3 else "moderate" if density>=1.5 else "slow"
    # 综合评分
    s = {'hook':20 if hook_level=='strong' else 10,'opening':20 if opening_level=='strong' else 10,
         'pleasure':20 if pleasure_level=='rich' else 10,'conflict':25 if conflict_level=='intense' else 15 if conflict_level=='moderate' else 5}
    s['rhythm'] = 15 if rhythm_level=='dynamic' else 8
    total = sum(s.values())
    return {'impulse_score':total,'hook':{'found':found_hooks,'score':hook_score,'level':hook_level},
            'opening':{'score':opening_score,'level':opening_level,'has_dialogue':has_dialogue,'has_action':has_action,'conflict_signals':head_conflict},
            'pleasure':{'count':len(found_pleasure),'types':found_pleasure,'level':pleasure_level},
            'rhythm':{'level':rhythm_level},'conflict':{'density':density,'level':conflict_level}}

BASE_DIR = Path(__file__).parent.parent
CHAPTERS_DIR = BASE_DIR / "content" / "chapters"
DASHBOARD_DIR = Path(__file__).parent
ARC_OUTLINE = BASE_DIR / "pages" / "arc-outline.json"
FRAMING = BASE_DIR / "pages" / "framing.json"
CHARACTERS = BASE_DIR / "dict" / "characters.json"
PLOT_THREADS = BASE_DIR / "pages" / "plot-threads.json"
MEMORY_BANK = BASE_DIR / "workspace" / "memory_bank.json"
SOUL_FILE = BASE_DIR.parent / "novel.SOUL.md"
EXPORT_DIR = BASE_DIR / "output" / "exports"
SCRIPTS_DIR = BASE_DIR / "scripts"

LLM_API_KEY = os.environ.get("AGNES_API_KEY", "")
LLM_BASE_URL = "https://apihub.agnes-ai.com/v1"
LLM_MODEL = "agnes-2.0-flash"
if not LLM_API_KEY:
    hermes_env = Path.home() / ".hermes" / ".env"
    if hermes_env.exists():
        for line in hermes_env.read_text(encoding='utf-8').split('\n'):
            if line.startswith("AGNES_API_KEY="):
                LLM_API_KEY = line.split("=", 1)[1].strip()
                break

# ==================== 数据层 ====================

def load_json(path):
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_chapter_file(chapter_num):
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if not path.exists():
        return None
    text = path.read_text(encoding='utf-8')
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
    cn_chars = len(re.findall(r'[\u4e00-\u9fff]', body))
    mtime = path.stat().st_mtime if path.exists() else 0
    return {'title': sections.get('Title','').strip(), 'meta': meta,
            'body': body[:500], 'cn_chars': cn_chars, 'status': meta.get('status','none'),
            'full_length': len(body), 'file_exists': True, 'mtime': mtime}

def load_chapter_plan(chapter_num):
    outline = load_json(ARC_OUTLINE)
    for vol in outline.get('volumes', outline.get('arcs', [])):
        for part in vol.get('parts', vol.get('stages', [])):
            cr = part.get('chapter_range', [0, 0])
            if cr[0] <= chapter_num <= cr[1]:
                plans = part.get('chapter_plans', []) or part.get('detailed_chapters', [])
                for plan in plans:
                    if plan.get('ch') == chapter_num:
                        return {'vol': vol['volume_number'], 'vol_title': vol['title'],
                                'part': part['part_number'], 'part_title': part['title'],
                                'plan': plan}
    return None

# ==================== 文件同步检测 ====================

SYNC_DB = BASE_DIR / "workspace" / ".sync_tracker.json"

def _load_sync_tracker():
    return load_json(SYNC_DB)

def _save_sync_tracker(data):
    save_json(SYNC_DB, data)

def _get_chapter_mtime(ch):
    p = CHAPTERS_DIR / f"ch{ch:03d}.nwd"
    return p.stat().st_mtime if p.exists() else 0

def detect_unsynced_chapters():
    """检测被修改但未同步的章节"""
    tracker = _load_sync_tracker()
    unsynced = []
    for nwd in sorted(CHAPTERS_DIR.glob('ch*.nwd')):
        ch = int(nwd.stem.replace('ch',''))
        last_sync = tracker.get(str(ch), 0)
        current_mtime = nwd.stat().st_mtime
        if current_mtime > last_sync:
            unsynced.append(ch)
    return unsynced

def mark_synced(chapter_num):
    """标记章节已同步"""
    tracker = _load_sync_tracker()
    tracker[str(chapter_num)] = _get_chapter_mtime(chapter_num)
    _save_sync_tracker(tracker)

def sync_single_chapter(chapter_num):
    """对单章执行同步（update_from_chapter）"""
    try:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "update_from_chapter.py"),
             str(CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd")],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, 'Path': os.environ.get('Path',''),
                 'AGNES_API_KEY': os.environ.get('AGNES_API_KEY','')}
        )
        if result.returncode != 0:
            return {'chapter': chapter_num, 'ok': False,
                    'error': (result.stderr or result.stdout or '同步脚本失败')[-1000:],
                    'returncode': result.returncode}
        mark_synced(chapter_num)
        return {'chapter': chapter_num, 'ok': True,
                'stdout': result.stdout[-500:], 'stderr': result.stderr[-500:],
                'returncode': result.returncode}
    except Exception as e:
        return {'chapter': chapter_num, 'ok': False, 'error': str(e)}

# ==================== 发布管线 ====================

def run_unified_preflight(chapter_num):
    """Use the canonical workflow preflight instead of parsing console text."""
    command = [sys.executable, str(SCRIPTS_DIR / 'workflow_pipeline.py'), '--preflight', str(chapter_num)]
    project_id = os.environ.get('NOVEL_PROJECT_ID', '').strip()
    project_root = os.environ.get('NOVEL_PROJECT_ROOT', '').strip()
    if project_id:
        command.extend(['--project-id', project_id])
    if project_root:
        command.extend(['--project-root', project_root])
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=150,
                                encoding='utf-8', errors='replace',
                                env={**os.environ, 'Path': os.environ.get('Path', '')})
        if result.returncode != 0:
            return {'ok': False, 'error': (result.stderr or result.stdout or '定稿前置检查失败')[-1000:]}
        payload = json.loads(result.stdout)
        return {'ok': bool(payload.get('allowed')), 'reason': payload.get('reason', ''),
                'quality_report': payload.get('report', {})}
    except (OSError, json.JSONDecodeError) as exc:
        return {'ok': False, 'error': f'无法读取统一定稿前置检查结果：{exc}'}

def publish_chapter(chapter_num):
    """一站式发布：统一前置检查 → 同步联动 → 导出 → 标记 final"""
    steps = []

    preflight = run_unified_preflight(chapter_num)
    steps.append({'step': 'unified_finalize_preflight', 'ok': preflight.get('ok', False),
                  'reason': preflight.get('reason', preflight.get('error', '')),
                  'quality_report': preflight.get('quality_report', {})})
    if not preflight.get('ok', False):
        return {'chapter': chapter_num, 'ok': False, 'steps': steps}

    # 关键联动失败时立即停止，不得继续发布。
    sync = sync_single_chapter(chapter_num)
    steps.append({'step': 'sync', 'ok': sync['ok'], 'output': sync.get('stdout','')})
    if not sync['ok']:
        return {'chapter': chapter_num, 'ok': False, 'steps': steps}

    # 导出成功后才改变工作文件的 final 状态。
    try:
        exp = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "export_pipeline.py"), 'txt',
             '--chapters', str(chapter_num)],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'Path': os.environ.get('Path','')}
        )
        export_ok = exp.returncode == 0
        steps.append({'step': 'export', 'ok': export_ok, 'output': exp.stdout[-200:], 'error': exp.stderr[-500:]})
        if not export_ok:
            return {'chapter': chapter_num, 'ok': False, 'steps': steps}
    except Exception as e:
        steps.append({'step': 'export', 'ok': False, 'error': str(e)})

    ch_path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    if not ch_path.exists():
        steps.append({'step': 'mark_final', 'ok': False, 'error': '章节文件不存在'})
        return {'chapter': chapter_num, 'ok': False, 'steps': steps}
    try:
        text = ch_path.read_text(encoding='utf-8')
        text = re.sub(r'status:\w+', 'status:final', text)
        ch_path.write_text(text, encoding='utf-8')
        mark_synced(chapter_num)
        steps.append({'step': 'mark_final', 'ok': True})
    except OSError as exc:
        steps.append({'step': 'mark_final', 'ok': False, 'error': str(exc)})
        return {'chapter': chapter_num, 'ok': False, 'steps': steps}
    return {'chapter': chapter_num, 'ok': True, 'steps': steps}

# ==================== 线索/伏笔管理 ====================

def get_threads_dashboard():
    """返回线索看板数据，含当前状态和进度"""
    data = load_json(PLOT_THREADS)
    threads = data.get('threads', [])
    checks = data.get('foreshadowing_checks', [])
    
    # 计算每条线索的完成度
    for t in threads:
        total = t.get('closure_chapter', 2000)
        hinted = t.get('first_hint_chapter', 1) > 0
        revealed = t.get('revelation_chapter', 0) < total
        closed = t.get('closure_chapter', 0) <= total
        t['progress_pct'] = sum([hinted, revealed, closed]) / 3 * 100
        t['total_chapters_span'] = total - t.get('first_hint_chapter', 1)
        if t.get('status') == 'hinted':
            t['progress_label'] = '已埋坑'
        elif t.get('status') == 'revealed':
            t['progress_label'] = '已揭晓'
        elif t.get('status') == 'closed':
            t['progress_label'] = '已闭环'
        else:
            t['progress_label'] = '待埋坑'
    
    return {'threads': threads, 'foreshadowing_checks': checks}

def update_thread_status(thread_id, new_status):
    """更新单条线索状态"""
    data = load_json(PLOT_THREADS)
    for t in data.get('threads', []):
        if t['id'] == thread_id:
            t['status'] = new_status
            save_json(PLOT_THREADS, data)
            return {'ok': True, 'thread_id': thread_id, 'status': new_status}
    return {'ok': False, 'error': f'未找到线索 {thread_id}'}

# ==================== 发布状态看板 ====================

def get_publish_dashboard():
    """返回所有章节的发布状态"""
    pub = _load_published()
    chapters = []
    for nwd in sorted(CHAPTERS_DIR.glob('ch*.nwd')):
        ch = int(nwd.stem.replace('ch',''))
        cf = load_chapter_file(ch)
        if cf:
            chapters.append({
                'chapter': ch,
                'title': cf['title'][:30],
                'cn_chars': cf['cn_chars'],
                'status': cf['status'],
                'has_plan': load_chapter_plan(ch) is not None,
                'has_published_version': str(ch) in pub,
            })
    return chapters

# ==================== 原有函数（dashboard/build_dashboard等保持不变）====================

def check_optimized(chapter_num):
    """Quick check if chapter has dialog + end hook."""
    cf = load_chapter_file(chapter_num)
    if not cf or not cf.get('file_exists'):
        return False
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    full = path.read_text(encoding='utf-8')
    meta_end = full.find('[Body]')
    body = full[meta_end+6:].strip() if meta_end >= 0 else ''
    cn = len(re.findall(r'[\u4e00-\u9fff]', body))
    if cn < 2000:
        return False
    dialog_chars = sum(len(m) for m in re.findall(r'"[^"]*"|[\u201c][^\u201d]*[\u201d]', body))
    dp = round(dialog_chars / max(len(body), 1) * 100, 1)
    has_end_hook = any(kw in body[-300:] for kw in
        ['突然','难道','接下来','等待','未知','选择','秘密','黑影','改变','召唤','监视','究竟',
         '悄无声息','不安','预兆','不对劲','是谁','怎么回事','倒影']) and len(body[-300:]) > 50
    return dp >= 8 and has_end_hook

def build_dashboard():
    return _db.build_dashboard()

def get_chapter_list(start,end):
    result = []
    for ch in range(start,end+1):
        plan=load_chapter_plan(ch); cf=load_chapter_file(ch)
        result.append({'chapter':ch,'has_plan':plan is not None,
            'title_suggestion':plan['plan']['title_suggestion'] if plan else '',
            'plot_type':plan['plan'].get('plot_type','') if plan else '',
            'exists':cf is not None and cf.get('file_exists',False),
            'cn_chars':cf['cn_chars'] if cf else 0,
            'status':cf['status'] if cf else 'none',})
    return result

def generate_review(chapter_num):
    result = _db.review_chapter(chapter_num)
    if isinstance(result, dict) and 'error' not in result:
        result['anti_ai_review_gate'] = get_review_gate(chapter_num)
    return result


def get_review_gate(chapter_num, content=None):
    """读取当前章节的 Anti-AI 内部评审 Gate 结果。"""
    try:
        if content is None:
            path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
            if not path.exists():
                return {'gate': 'BLOCKED', 'level': '一般', 'next_action': '章节不存在'}
            content = path.read_text(encoding='utf-8')
        body_match = re.search(r'\[Body\]\s*(.*)', content, re.DOTALL)
        body = body_match.group(1).strip() if body_match else content
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        from anti_ai_review_gate import evaluate_text
        return evaluate_text(body).to_dict()
    except Exception as exc:
        return {
            'gate': 'GATE_ERROR',
            'level': '一般',
            'risk_score': 0,
            'naturalness_score': 0,
            'evidence': [str(exc)],
            'next_action': '评审 Gate 不可用，禁止直接发布并转人工检查。',
        }


def get_world_model_summary():
    """同步并返回 World Model 摘要。"""
    try:
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        from world_model_adapter import sync_model
        model = sync_model()
        counts = model.get('summary', {})
        states = {}
        for item in model.get('entities', []) + model.get('systems', []):
            key = f"{item.get('status', 'unknown')}:{item.get('visibility', 'unknown')}"
            states[key] = states.get(key, 0) + 1
        return {'schema_version': model.get('schema_version'), 'model_version': model.get('model_version'),
                'summary': counts, 'states': states, 'sources': model.get('sources', [])}
    except Exception as exc:
        return {'error': str(exc)}


def get_context_manifest(chapter_num):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    from world_model_adapter import write_context_manifest
    return write_context_manifest(chapter_num)


def get_postcheck(chapter_num):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    from continuation_postcheck import run_postcheck
    return run_postcheck(chapter_num)

def ai_write_chapter(chapter_num):
    plan = load_chapter_plan(chapter_num)
    if not plan: return {'error':'该章没有规划'}
    p = plan['plan']
    specs = [f"章节: 第{chapter_num}章 - {p.get('title_suggestion','')}",
             f"类型: {p.get('plot_type','')}", f"字数: {p.get('word_target','2000-4000')}",
             f"张力: {p.get('tension_target',5)}/10"]
    if p.get('required_characters'): specs.append(f"出场: {', '.join(p['required_characters'])}")
    if p.get('required_locations'): specs.append(f"场景: {', '.join(p['required_locations'])}")
    if p.get('hooks_for_next'): specs.append(f"章末钩子: {p['hooks_for_next']}")
    if p.get('foreshadowing_to_plant'): specs.append(f"伏笔: {', '.join(p['foreshadowing_to_plant'])}")
    prev = load_chapter_file(chapter_num-1) if chapter_num>1 else None
    prev_summary = f"前章(ch{chapter_num-1:03d})字数:{prev.get('cn_chars',0)}" if prev else ""
    system = f"你是网络小说作家「长生纪」。\n规范：2000-4000字，对话15-60%，开头有钩子，章末留悬念。\n\n当前规划：\n{chr(10).join(specs)}\n\n{prev_summary}"
    messages = [{"role":"system","content":system},
                {"role":"user","content":f"请生成第{chapter_num}章正文，包含[Title]、[ChapterMeta]、[Body]三部分。"}]
    payload = json.dumps({'model':LLM_MODEL,'messages':messages,'max_tokens':16000,'temperature':0.8}).encode()
    req = urllib.request.Request(f"{LLM_BASE_URL}/chat/completions",payload)
    req.add_header('Content-Type','application/json')
    req.add_header('Authorization',f'Bearer {LLM_API_KEY}')
    try:
        resp = urllib.request.urlopen(req,timeout=300)
        result = json.loads(resp.read())['choices'][0]['message']['content']
    except Exception as e:
        return {'error':str(e)}
    nwd = result
    if '[Title]' not in nwd:
        nwd = f"[Title]\n第{chapter_num}章 {p.get('title_suggestion','')}\n\n[ChapterMeta]\nchapter_number:{chapter_num}\nstatus:draft\n\n[Body]\n{nwd}"
    path = CHAPTERS_DIR / f"ch{chapter_num:03d}.nwd"
    path.write_text(nwd.strip(),encoding='utf-8')
    cn = len(re.findall(r'[\u4e00-\u9fff]',nwd))
    return {'chapter':chapter_num,'cn_chars':cn,'status':'draft','message':'生成完成'}

# ==================== 版本管理 ====================

VERSIONS_DIR = BASE_DIR / "output" / "versions"
PUBLISHED_MARKER = BASE_DIR / "workspace" / ".published_versions.json"

def _load_published():
    return load_json(PUBLISHED_MARKER)

def _save_published(data):
    save_json(PUBLISHED_MARKER, data)

def save_version(chapter_num, content, label=""):
    """保存章节版本快照，返回版本ID"""
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    vid = f"ch{chapter_num:03d}_{ts}"
    vpath = VERSIONS_DIR / f"{vid}.nwd"
    vpath.write_text(content, encoding='utf-8')
    # 记录版本元数据
    meta_path = VERSIONS_DIR / f"{vid}.meta.json"
    cn_chars = len(re.findall(r'[\u4e00-\u9fff]', content))
    meta = {'version_id': vid, 'chapter': chapter_num, 'timestamp': ts,
            'cn_chars': cn_chars, 'label': label or ''}
    save_json(meta_path, meta)
    return vid

def get_versions(chapter_num):
    """获取某章的所有版本列表"""
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    versions = []
    for f in sorted(VERSIONS_DIR.glob(f'ch{chapter_num:03d}_*.meta.json'), reverse=True):
        v = load_json(f)
        if v:
            versions.append(v)
    # 检查已发布版本
    pub = _load_published()
    pub_ver = pub.get(str(chapter_num))
    if pub_ver:
        for v in versions:
            v['is_published'] = (v['version_id'] == pub_ver)
    return versions

def get_published_version(chapter_num):
    """获取某章的已发布版本内容"""
    pub = _load_published()
    vid = pub.get(str(chapter_num))
    if not vid:
        return None
    vpath = VERSIONS_DIR / f"{vid}.nwd"
    if vpath.exists():
        return {'version_id': vid, 'content': vpath.read_text(encoding='utf-8')}
    return None

# ==================== 三级层级树 ====================

def get_chapter_tree():
    return _db.get_chapter_tree(max_chapters=50)

# ==================== HTTP 服务器 ====================

PORT = 8765

class DashboardHandler(BaseHTTPRequestHandler):
    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin','*')
        self.send_header('Access-Control-Allow-Methods','GET,POST,OPTIONS')
        self.send_header('Access-Control-Allow-Headers','Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data,ensure_ascii=False).encode('utf-8'))

    def _send_file(self, filepath):
        ext = Path(filepath).suffix.lower()
        mime = {'html':'text/html','css':'text/css','js':'application/javascript',
                'png':'image/png','svg':'image/svg+xml'}
        ct = mime.get(ext.lstrip('.'),'application/octet-stream')
        try:
            with open(filepath,'rb') as f:
                self.send_response(200)
                self.send_header('Content-Type',f'{ct}; charset=utf-8')
                self.end_headers()
                self.wfile.write(f.read())
        except FileNotFoundError:
            self._send_json({'error':'Not Found'},404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin','*')
        self.send_header('Access-Control-Allow-Methods','GET,POST,OPTIONS')
        self.send_header('Access-Control-Allow-Headers','Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path); path = parsed.path; params = parse_qs(parsed.query)
        if path == '/api/health':
            self._send_json({'status':'ok','port':PORT,'chapters':len(list(CHAPTERS_DIR.glob('ch*.nwd')))})
        elif path == '/api/dashboard':
            self._send_json(build_dashboard())
        elif path == '/api/chapters':
            self._send_json(get_chapter_list(int(params.get('start',[1])[0]),int(params.get('end',[20])[0])))
        elif path.startswith('/api/chapter/') and path.endswith('/review'):
            self._send_json(generate_review(int(path.split('/')[3])))
        elif path.startswith('/api/chapter/') and path.endswith('/review-gate'):
            self._send_json(get_review_gate(int(path.split('/')[3])))
        elif path.startswith('/api/chapter/') and path.endswith('/context-manifest'):
            self._send_json(get_context_manifest(int(path.split('/')[3])))
        elif path.startswith('/api/chapter/') and path.endswith('/postcheck'):
            self._send_json(get_postcheck(int(path.split('/')[3])))
        elif path.startswith('/api/chapter/') and path.endswith('/full'):
            ch = int(path.split('/')[3])
            cf = load_chapter_file(ch)
            pub = get_published_version(ch)
            vers = get_versions(ch)
            content = ''
            if cf:
                p = CHAPTERS_DIR / f"ch{ch:03d}.nwd"
                content = p.read_text(encoding='utf-8')
            self._send_json({'chapter':ch,'content':content,'file':cf,
                             'published':pub,'versions':vers[:20]})
        elif path.startswith('/api/chapter/') and path.endswith('/highlights'):
            ch = int(path.split('/')[3])
            self._send_json(_db.get_highlights(ch))
        elif path.startswith('/api/chapter/'):
            ch = int(path.split('/')[3])
            self._send_json({'chapter':ch,'file':load_chapter_file(ch),'plan':load_chapter_plan(ch)})
        elif path.startswith('/api/plan/'):
            self._send_json(load_chapter_plan(int(path.split('/')[3])) or {'error':'无规划'})
        elif path == '/api/threads':
            self._send_json(get_threads_dashboard())
        elif path == '/api/sync-status':
            self._send_json({'unsynced':detect_unsynced_chapters()})
        elif path == '/api/publish-dashboard':
            self._send_json(get_publish_dashboard())
        elif path == '/api/specs':
            framing = load_json(FRAMING)
            soul = SOUL_FILE.read_text(encoding='utf-8')[:2000] if SOUL_FILE.exists() else ""
            self._send_json({'framing': framing.get('_meta',{}), 'power_system': framing.get('power_system',{}),
                             'unique_selling_point': framing.get('framing',{}).get('unique_selling_point',''),
                             'theme': framing.get('framing',{}).get('theme',''),
                             'tone': framing.get('framing',{}).get('tone',''),
                             'soul_excerpt': soul[:1000]})
        elif path == '/api/world-model':
            self._send_json(get_world_model_summary())
        elif path == '/api/world':
            framing = load_json(FRAMING)
            chars = load_json(CHARACTERS)
            outline = load_json(ARC_OUTLINE)
            self._send_json({
                'power_system': framing.get('power_system', {}),
                'map_tiers': framing.get('map_tiers', []),
                'characters': {
                    'protagonist': chars.get('protagonist', {}),
                    'main_characters': chars.get('main_characters', {}),
                },
                'volumes': outline.get('volumes', outline.get('arcs', []))[:4] if outline else [],
            })
        elif path == '/api/tree':
            self._send_json(get_chapter_tree())
        elif path.startswith('/api/chapter/') and path.endswith('/impulse'):
            ch = int(path.split('/')[3])
            body = ''
            cf = load_chapter_file(ch)
            if cf:
                p = CHAPTERS_DIR / f"ch{ch:03d}.nwd"
                body = p.read_text(encoding='utf-8')
                meta_end = body.find('[Body]')
                if meta_end >= 0: body = body[meta_end+6:].strip()
            self._send_json(analyze_impulse(body))
        elif path.startswith('/api/chapter/') and path.endswith('/versions'):
            ch = int(path.split('/')[3])
            self._send_json({'chapter':ch,'versions':get_versions(ch),
                             'published':get_published_version(ch)})
        elif path == '/api/quality-summary':
            try:
                qs = []
                for ch in range(1, 11):
                    cf = load_chapter_file(ch)
                    if not cf or not cf.get('file_exists'):
                        qs.append({'chapter':ch,'exists':False}); continue
                    p = CHAPTERS_DIR / f"ch{ch:03d}.nwd"
                    full = p.read_text(encoding='utf-8')
                    me = full.find('[Body]')
                    body = full[me+6:].strip() if me >= 0 else ''
                    cn = len(re.findall(r'[\u4e00-\u9fff]', body))
                    dlog = sum(len(m) for m in re.findall(r'"[^"]*"|[\u201c][^\u201d]*[\u201d]', body))
                    dp = round(dlog / max(len(body),1) * 100, 1)
                    hooks = [kw for kw in ['突然','难道','为什么','究竟','意外','震惊','黑影','怎么回事']
                             if kw in body[:300]]
                    end_hooks = [kw for kw in ['突然','难道','接下来','等待','未知','选择','秘密','黑影','改变','召唤','监视','究竟','悄无声息','不安','预兆','不对劲','是谁','怎么回事','倒影']
                                 if kw in body[-300:]]
                    opt = dp >= 8 and len(end_hooks) > 0
                    qs.append({'chapter':ch,'cn_chars':cn,'dialog_pct':dp,
                               'hooks':hooks,'end_hooks':end_hooks,'optimized':opt,
                               'title':cf.get('title','')})
                self._send_json({'chapters':qs})
            except Exception as e:
                self._send_json({'error':str(e)},500)
        elif path == '/' or path == '/index.html':
            self._send_file(DASHBOARD_DIR / 'index.html')
        else:
            fp = DASHBOARD_DIR / path.lstrip('/')
            if fp.exists() and fp.is_file(): self._send_file(fp)
            else: self._send_json({'error':'Not Found'},404)

    def do_POST(self):
        parsed = urlparse(self.path); path = parsed.path; params = parse_qs(parsed.query)
        content_len = int(self.headers.get('Content-Length',0))
        body = self.rfile.read(content_len).decode('utf-8') if content_len else '{}'
        
        if path.startswith('/api/chapter/') and path.endswith('/ai'):
            self._send_json(ai_write_chapter(int(path.split('/')[3])))
        elif path.startswith('/api/chapter/') and path.endswith('/status'):
            ch = int(path.split('/')[3])
            ns = params.get('status',['final'])[0]
            if ns == 'final': self._send_json({'error':'只能直接设置 draft/review；final 必须经过统一发布门禁'},409); return
            if ns not in ['draft','review']: self._send_json({'error':'无效状态'},400); return
            cp = CHAPTERS_DIR / f"ch{ch:03d}.nwd"
            if cp.exists():
                cp.write_text(re.sub(r'status:\w+',f'status:{ns}',cp.read_text(encoding='utf-8')),encoding='utf-8')
                self._send_json({'chapter':ch,'status':ns})
            else: self._send_json({'error':'文件不存在'},404)
        elif path.startswith('/api/publish/'):
            self._send_json(publish_chapter(int(path.split('/')[3])))
        elif path.startswith('/api/sync/'):
            ch = int(path.split('/')[3])
            self._send_json(sync_single_chapter(ch))
        elif path == '/api/sync-all':
            unsynced = detect_unsynced_chapters()
            results = [sync_single_chapter(ch) for ch in unsynced]
            self._send_json({'ok':True,'synced':len(results),'results':results})
        elif path.startswith('/api/chapter/') and path.endswith('/save'):
            ch = int(path.split('/')[3])
            data = json.loads(body)
            new_content = data.get('content', '')
            label = data.get('label', '')
            if not new_content:
                self._send_json({'error':'内容为空'},400); return
            # 保存前自动创建版本快照
            vid = save_version(ch, new_content, label)
            # 写入工作文件
            cp = CHAPTERS_DIR / f"ch{ch:03d}.nwd"
            cp.write_text(new_content, encoding='utf-8')
            cn = len(re.findall(r'[\u4e00-\u9fff]', new_content))
            self._send_json({'chapter':ch,'version_id':vid,'cn_chars':cn,'ok':True})
        elif path.startswith('/api/chapter/') and path.endswith('/publish-version'):
            ch = int(path.split('/')[3])
            data = json.loads(body)
            vid = data.get('version_id', '')
            if not vid:
                self._send_json({'error':'version_id 必填'},400); return
            reviewer_id = str(data.get('reviewer_id', '')).strip()
            approval_note = str(data.get('approval_note', '')).strip()
            if not data.get('human_approved') or len(reviewer_id) < 2 or not approval_note:
                self._send_json({'error':'发布需要具名人工审核确认和审批说明','code':'HUMAN_APPROVAL_REQUIRED'},409); return
            vpath = VERSIONS_DIR / f"{vid}.nwd"
            if not vpath.exists():
                self._send_json({'error':'版本正文不存在或不属于当前项目'},404); return
            gate_content = vpath.read_text(encoding='utf-8')
            gate = get_review_gate(ch, gate_content)
            if gate.get('gate') in ('BLOCKED', 'GATE_ERROR'):
                self._send_json({'error':'Anti-AI Gate 阻断发布','code':'REVIEW_GATE_BLOCKED','review_gate':gate},409); return
            if str(SCRIPTS_DIR) not in sys.path:
                sys.path.insert(0, str(SCRIPTS_DIR))
            from quality_gate_v2 import configure_context as configure_quality_context, process_chapter_with_quality
            from workflow_pipeline import preflight_allows_finalize, record_human_approval
            configure_quality_context(os.environ.get('NOVEL_PROJECT_ID') or None, os.environ.get('NOVEL_PROJECT_ROOT') or None)
            quality_report = process_chapter_with_quality(str(vpath), auto_repair=False)
            allowed, reason = preflight_allows_finalize(quality_report)
            if not allowed:
                self._send_json({'error':'统一质量门禁未通过','code':'QUALITY_GATE_BLOCKED',
                                 'reason':reason,'quality_report':quality_report},409); return
            approval = record_human_approval(
                ch, reviewer_id, approval_note, source='dashboard_publish', content=gate_content
            )
            pub = _load_published()
            pub[str(ch)] = vid
            _save_published(pub)
            # 同时将.nwd内容替换为发布版本
            cp = CHAPTERS_DIR / f"ch{ch:03d}.nwd"
            cp.write_text(vpath.read_text(encoding='utf-8'), encoding='utf-8')
            mark_synced(ch)
            self._send_json({'chapter':ch,'published_version_id':vid,'human_approval':approval,'ok':True})
        elif path == '/api/threads/update':
            data = json.loads(body)
            self._send_json(update_thread_status(data.get('id',''),data.get('status','open')))
        else:
            self._send_json({'error':'Not Found'},404)

    def log_message(self, format, *args):
        pass

def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    host = '127.0.0.1'
    
    # 端口冲突自愈：最多尝试3次，换端口
    for attempt in range(3):
        try:
            server = HTTPServer((host, port), DashboardHandler)
            break
        except OSError:
            if attempt == 2:
                port = PORT + 1
            else:
                import time
                time.sleep(1)
    else:
        print(f'  [X] 端口 {PORT} 和 {PORT+1} 均被占用，请手动释放')
        return
    
    url = f'http://127.0.0.1:{port}'
    print(f'  [OK] 写作仪表盘 v3: {url}')
    print(f'  [OK] 含卷/篇/章 + 朱雀反检测 + 自动重连')
    print(f'  [OK] 按 Ctrl+C 停止服务器')
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n  [OK] 服务器已停止')
        server.server_close()
    except Exception as e:
        print(f'\n  [X] 服务器异常: {e}')
        server.server_close()

def start_daemon():
    """守护进程模式：崩溃后自动重启"""
    import time, sys
    while True:
        try:
            main()
        except SystemExit: break
        except Exception as e:
            print(f'\n  [!] 服务器崩溃 ({e})，5秒后重启...')
            time.sleep(5)
            continue
        break

if __name__ == '__main__':
    if '--daemon' in sys.argv:
        start_daemon()
    else:
        main()

"""API — 章节 CRUD + 审核"""
import re
import sys
from pathlib import Path
from fastapi import APIRouter, HTTPException
from noveldb import NovelDB
from hitl import HITLStore
from schemas import *

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from anti_ai_review_gate import evaluate_text

router = APIRouter(prefix='/api/chapter')
db = NovelDB()
hitl_store = HITLStore(db)

@router.get('/{ch}/full', response_model=ChapterFull)
def get_chapter_full(ch: int):
    """获取单章完整内容"""
    cf = db.get_chapter(ch)
    content = ''
    if cf:
        path = db.CHAPTERS / f"ch{ch:03d}.nwd"
        if path.exists():
            content = path.read_text(encoding='utf-8')
    return ChapterFull(
        chapter=ch,
        content=content,
        file=ChapterFile(**cf['summary']) if cf else None,
        published=db.get_published(ch),
        versions=db.get_versions(ch),
    )

@router.get('/{ch}/review', response_model=ChapterReview)
def get_chapter_review(ch: int):
    """全维度审核"""
    result = db.review_chapter(ch)
    if 'error' in result:
        raise HTTPException(404, result['error'])
    result['anti_ai_review_gate'] = get_review_gate(ch)
    return ChapterReview(**result)


def get_review_gate(ch: int, content: str = None):
    if content is None:
        path = db.CHAPTERS / f'ch{ch:03d}.nwd'
        if not path.exists():
            raise HTTPException(404, '章节不存在')
        content = path.read_text(encoding='utf-8')
    match = re.search(r'\[Body\]\s*(.*)', content, re.DOTALL)
    body = match.group(1).strip() if match else content
    return evaluate_text(body).to_dict()


@router.get('/{ch}/review-gate')
def get_chapter_review_gate(ch: int):
    return get_review_gate(ch)

@router.get('/{ch}/impulse')
def get_chapter_impulse(ch: int):
    """冲动检测"""
    cf = db.get_chapter(ch)
    if not cf:
        raise HTTPException(404, '章节不存在')
    # Use the impulse engine logic from dashboard_server
    body = cf.get('body', '')
    # (imported inline for simplicity)
    return analyze_impulse(body)

@router.get('/{ch}/versions')
def get_chapter_versions(ch: int):
    """版本历史"""
    return {'chapter': ch, 'versions': db.get_versions(ch)}

@router.get('/{ch}/version/{version_id}')
def get_chapter_version(ch: int, version_id: str):
    """读取指定版本正文，供差异编辑器选择 AI 草稿/人工手稿。"""
    versions = db.get_versions(ch)
    if not any(item.get('version_id') == version_id for item in versions):
        raise HTTPException(404, '版本不存在或不属于该章节')
    version_dir = db.context.versions_dir if getattr(db, 'context', None) else db.base / 'output' / 'versions'
    path = version_dir / f'{version_id}.nwd'
    if not path.exists():
        raise HTTPException(404, '版本正文不存在')
    return {'chapter': ch, 'version_id': version_id, 'content': path.read_text(encoding='utf-8')}

@router.post('/{ch}/save', response_model=ChapterSaveResponse)
def save_chapter(ch: int, req: ChapterSaveRequest):
    """保存章节"""
    version_id = db.save_chapter(ch, req.content, req.label)
    cn = len(re.findall(r'[\u4e00-\u9fff]', req.content))
    hitl_store.record_chapter_snapshot(ch, cn)
    if not hitl_store.markers(ch):
        highlights = db.get_highlights(ch).get('highlights', [])
        if highlights:
            hitl_store.save_markers(
                ch,
                [
                    {
                        'start': item.get('start'),
                        'end': item.get('end'),
                        'label': item.get('label', 'AI标记'),
                        'text': item.get('word', ''),
                        'level': item.get('level', 'medium'),
                        'color': item.get('color', ''),
                    }
                    for item in highlights
                ],
                source='ai_highlight',
            )
    return ChapterSaveResponse(chapter=ch, version_id=version_id, cn_chars=cn, ok=True)

@router.post('/{ch}/publish-version')
def publish_chapter_version(ch: int, data: dict):
    """发布版本"""
    vid = data.get('version_id', '')
    if not vid:
        raise HTTPException(400, 'version_id 必填')
    if not data.get('human_approved'):
        raise HTTPException(409, '需要人工审核确认后才能发布')
    version_dir = db.context.versions_dir if getattr(db, 'context', None) else db.base / 'output' / 'versions'
    version_path = version_dir / f'{vid}.nwd'
    if not version_path.exists():
        raise HTTPException(404, '版本正文不存在或不属于当前项目')
    gate = get_review_gate(ch, version_path.read_text(encoding='utf-8'))
    if gate.get('gate') in ('BLOCKED', 'GATE_ERROR'):
        raise HTTPException(409, detail={'message': 'Anti-AI Gate 阻断发布', 'review_gate': gate})
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    from quality_gate_v2 import configure_context as configure_quality_context, process_chapter_with_quality
    from workflow_pipeline import preflight_allows_finalize
    configure_quality_context(db.project_id, db.context.project_root if getattr(db, 'context', None) else None)
    report = process_chapter_with_quality(str(version_path), auto_repair=False)
    allowed, reason = preflight_allows_finalize(report)
    if not allowed:
        raise HTTPException(409, detail={'message': '统一质量门禁未通过', 'reason': reason, 'quality_report': report})
    db.publish_chapter(ch, vid)
    return {'chapter': ch, 'published_version_id': vid, 'ok': True}

@router.get('/{ch}/characters')
def get_chapter_characters(ch: int):
    """获取该章出场角色及其性格"""
    cf = db.get_chapter(ch)
    if not cf:
        return []
    body = cf.get('body', '')
    chars = db.get_characters()
    result = []
    # 从主角+配角+反派中匹配
    all_chars = {'protagonist': chars.get('protagonist', {})}
    for role in ('allies', 'antagonists', 'mentors'):
        for c in chars.get('main_characters', {}).get(role, []):
            all_chars[c['name']] = c
    for name, data in all_chars.items():
        if name in body and len(name) > 1:
            personality = data.get('personality', data.get('personality', []))
            if isinstance(personality, list):
                personality = '、'.join(personality[:3])
            result.append({
                'name': name,
                'personality': personality or data.get('role', ''),
                'role': data.get('role', ''),
            })
    return result

@router.post('/{ch}/status')
def set_chapter_status(ch: int, status: str = 'final'):
    """设置章节状态"""
    from pathlib import Path
    cp = db.CHAPTERS / f"ch{ch:03d}.nwd"
    if not cp.exists():
        raise HTTPException(404, '文件不存在')
    if status == 'final':
        raise HTTPException(409, '不能直接设置 final；请通过 publish-version 并提供人工审核确认')
    if status not in ('draft', 'review'):
        raise HTTPException(400, '无效状态')
    import re as _re
    cp.write_text(_re.sub(r'status:\w+', f'status:{status}', cp.read_text(encoding='utf-8')), encoding='utf-8')
    return {'chapter': ch, 'status': status}


# ===== 冲动引擎（内联）=====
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
    if not body or len(body) < 100:
        return {"impulse_score":0,"error":"内容不足"}
    # Opening analysis
    opening = body[:800]
    hook_score = 0; found_hooks = []
    for ht in _HOOK_TYPES:
        for pat in ht['patterns']:
            if re.search(pat, opening):
                hook_score += ht['weight']
                found_hooks.append(ht)
                break
    # Pleasure detection
    pleasure_types = []; pleasure_count = 0
    for pid, pname, pats in _PLEASURE_PATTERNS:
        if any(re.search(p, body) for p in pats):
            pleasure_types.append(pname)
            pleasure_count += 1
    # End hook
    end_text = body[-500:]
    end_hook_score = 0
    for ht in _HOOK_TYPES:
        for pat in ht['patterns']:
            if re.search(pat, end_text):
                end_hook_score += ht['weight']
                break
    # Score
    total = min(round(hook_score * 0.4 + end_hook_score * 0.3 + pleasure_count * 15), 100)
    return {
        "impulse_score": total,
        "opening": {"score": min(hook_score, 50)},
        "hook": {"score": min(end_hook_score, 30), "found": [{"type":h['name']} for h in found_hooks[:3]]},
        "pleasure": {"count": pleasure_count, "types": pleasure_types},
    }

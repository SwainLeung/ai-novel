"""API — 剧情线/伏笔"""
from fastapi import APIRouter, HTTPException
from noveldb import NovelDB
from schemas import ThreadsData, ThreadItem, ThreadUpdateRequest
from datetime import datetime

router = APIRouter(prefix='/api')
db = NovelDB()

def _compute_progress(t, current_chapter=30):
    """计算伏笔解开进度（基于已优化的章节位置）"""
    fh = t.get('first_hint_chapter', 0)
    dev = t.get('development_chapters', [])
    rv = t.get('revelation_chapter', 0)
    cl = t.get('closure_chapter', 0)
    
    # 关键节点
    milestones = sorted(set([fh] + dev + [rv, cl]))
    # 当前已到达的里程碑数
    reached = sum(1 for m in milestones if m <= current_chapter and m > 0)
    total = len(milestones)
    
    if total == 0:
        return 0.0, '未开始'
    
    pct = round(reached / total * 100, 1)
    
    # 文字描述
    status = t.get('status', 'open')
    if status == 'closed':
        label = '✅ 已闭环'
    elif status == 'revealed':
        label = '🟠 已揭晓'
    elif reached == 0:
        label = '🔵 未开始'
    elif reached < total / 2:
        label = f'🟡 初探 ({reached}/{total}块拼图)'
    elif reached < total - 1:
        label = f'🟠 深入 ({reached}/{total}块拼图)'
    else:
        label = f'🔴 接近揭晓 ({reached}/{total}块拼图)'
    
    return pct, label

@router.get('/threads', response_model=ThreadsData)
def get_threads():
    """获取剧情线列表（含拼图进度）"""
    raw = db.get_threads()
    threads = []
    for t in raw:
        pct, label = _compute_progress(t)
        item = ThreadItem(
            id=t.get('id', ''),
            name=t.get('name', ''),
            type=t.get('type', ''),
            importance=t.get('importance', 5),
            status=t.get('status', 'open'),
            description=t.get('description', '')[:200],
            first_hint_chapter=t.get('first_hint_chapter', 0),
            development_chapters=t.get('development_chapters', []),
            revelation_chapter=t.get('revelation_chapter', 0),
            closure_chapter=t.get('closure_chapter', 0),
            characters_involved=t.get('characters_involved', []),
            expected_twist=t.get('expected_twist', '')[:100],
            progress_pct=pct,
            progress_label=label,
        )
        threads.append(item)
    return ThreadsData(threads=threads)

@router.post('/threads/update')
def update_thread(req: ThreadUpdateRequest):
    """更新剧情线状态"""
    ok = db.update_thread(req.id, req.status)
    if not ok:
        raise HTTPException(400, '更新失败')
    return {'ok': True}

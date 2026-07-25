"""API — Dashboard 进度统计"""
from fastapi import APIRouter
from noveldb import NovelDB
from schemas import DashboardData, QualitySummary

router = APIRouter(prefix='/api')
db = NovelDB()

@router.get('/dashboard', response_model=DashboardData)
def get_dashboard():
    """进度面板数据"""
    return DashboardData(**db.build_dashboard())

@router.get('/tree')
def get_tree():
    """章节目录树"""
    return db.get_chapter_tree(max_chapters=50)

@router.get('/quality-summary', response_model=QualitySummary)
def get_quality_summary():
    """质量摘要 (ch001-010)"""
    qs = []
    for ch in range(1, 11):
        cf = db.get_chapter(ch)
        if not cf:
            qs.append({'chapter': ch, 'exists': False})
            continue
        body = cf.get('body', '')
        import re
        cn = len(re.findall(r'[\u4e00-\u9fff]', body))
        dlog = sum(len(m) for m in re.findall(r'"[^"]*"|[\u201c][^\u201d]*[\u201d]', body))
        dp = round(dlog / max(len(body), 1) * 100, 1)
        hooks = [kw for kw in ['突然','难道','为什么','究竟','意外','震惊','黑影','怎么回事'] if kw in body[:300]]
        end_hooks = [kw for kw in ['突然','难道','接下来','等待','未知','选择','秘密','黑影','改变','召唤','监视','究竟','悄无声息','不安','预兆','不对劲','是谁','怎么回事','倒影'] if kw in body[-300:]]
        qs.append(QualityItem(chapter=ch, cn_chars=cn, dialog_pct=dp, hooks=hooks, end_hooks=end_hooks, optimized=dp>=8 and len(end_hooks)>0, title=cf.get('title','')))
    return QualitySummary(chapters=qs)

@router.get('/specs')
def get_specs():
    """小说规格/元数据"""
    framing = db._read_json('framing', {})
    return {
        'framing': framing.get('_meta', {}),
        'power_system': framing.get('power_system', {}),
        'unique_selling_point': framing.get('framing', {}).get('unique_selling_point', ''),
        'selling_point': framing.get('framing', {}).get('selling_point', ''),
        'theme': framing.get('framing', {}).get('theme', ''),
        'tone': framing.get('framing', {}).get('tone', ''),
    }

from schemas import QualityItem

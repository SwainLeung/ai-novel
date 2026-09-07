#!/usr/bin/env python3
"""
server.py 鈥?FastAPI 鍚庣锛堟浛浠ｆ棫鐨?dashboard_server.py锛?鍚姩: python server.py
API鏂囨。: http://127.0.0.1:8765/docs
"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _select_dashboard_context():
    project_id = os.environ.get('NOVEL_PROJECT_ID', '').strip() or None
    project_root = os.environ.get('NOVEL_PROJECT_ROOT', '').strip() or None
    if '--project-id' in sys.argv:
        index = sys.argv.index('--project-id')
        project_id = sys.argv[index + 1]
    if '--project-root' in sys.argv:
        index = sys.argv.index('--project-root')
        project_root = sys.argv[index + 1]
    if project_id:
        os.environ['NOVEL_PROJECT_ID'] = project_id
    if project_root:
        os.environ['NOVEL_PROJECT_ROOT'] = project_root
    return project_id, project_root

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse
import uvicorn
SCRIPTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'scripts'))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from project_context import list_projects, resolve_context
from initial_book_blueprint import advance_to_rough_outline, generate_initial_blueprint, get_blueprint, get_writing_plan, select_volume
from candidate_volume_readiness import readiness_summary
from golden_three_candidates import get_golden_three_candidates, get_golden_three_dashboard
from generate_volume_one_candidate_drafts import (
    get_volume_one_candidate_dashboard,
    get_volume_one_workflow_dashboard,
    update_volume_one_candidate_draft,
)
from author_feedback_candidate_pipeline import author_feedback_status, confirm_human_candidate_draft
from adaptation_first_candidate import dashboard as adaptation_first_dashboard
from candidate_output_metrics import dashboard as output_metrics_dashboard
from candidate_version_archive import (
    compare_candidate_versions,
    list_candidate_versions,
    restore_candidate_draft,
    dashboard as versions_dashboard,
)

_DASHBOARD_PROJECT_ID, _DASHBOARD_PROJECT_ROOT = _select_dashboard_context()
CURRENT_CONTEXT = resolve_context(
    _DASHBOARD_PROJECT_ID,
    project_root=_DASHBOARD_PROJECT_ROOT,
)
app = FastAPI(title=f"{CURRENT_CONTEXT.title} - Writing Workbench", version="3.0")

# Static frontend directory.
STATIC_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount('/static', StaticFiles(directory=STATIC_DIR), name='static')

# API 璺敱
from api.chapters import router as chapters_router
from api.dashboard import router as dashboard_router
from api.world import router as world_router
from api.threads import router as threads_router
from api.hitl import router as hitl_router

app.include_router(chapters_router)
app.include_router(dashboard_router)
app.include_router(world_router)
app.include_router(threads_router)
app.include_router(hitl_router)

# 鍚屾/鍙戝竷 绔偣锛堢畝鍖栦负鐩存帴鍦?noveldb 涓婃搷浣滐級
from noveldb import NovelDB
db = NovelDB()

@app.get('/api/project/list')
def project_list():
    return list_projects()

@app.get('/api/project/current')
def project_current():
    return CURRENT_CONTEXT.describe()

@app.get('/api/blueprint')
def blueprint_current():
    return get_blueprint(CURRENT_CONTEXT.project_id)

def _writing_access() -> dict:
    blueprint = get_blueprint(CURRENT_CONTEXT.project_id)
    selection = blueprint.get('human_selection') or {}
    selected_volume = selection.get('volume')
    return {
        'project_id': CURRENT_CONTEXT.project_id,
        'allowed': bool(selected_volume),
        'selected_volume': selected_volume,
        'reviewer_id': selection.get('reviewer_id'),
        'reason': 'a named human must select a candidate volume before opening the writing dashboard'
        if not selected_volume else 'named human volume selection recorded',
    }

@app.get('/api/writing-access')
def writing_access():
    return _writing_access()

@app.get('/api/writing-plan')
def writing_plan():
    try:
        return get_writing_plan(CURRENT_CONTEXT.project_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

@app.get('/api/volume-readiness')
def volume_readiness():
    try:
        return readiness_summary(CURRENT_CONTEXT.project_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

@app.get('/api/golden-three')
def golden_three():
    result = get_golden_three_candidates(CURRENT_CONTEXT.project_id)
    if not result:
        raise HTTPException(404, "golden-three candidates have not been prepared")
    return result

@app.get('/api/golden-three/dashboard')
def golden_three_dashboard():
    result = get_golden_three_dashboard(CURRENT_CONTEXT.project_id)
    if not result.get('detailed_outline') and not result.get('drafts'):
        raise HTTPException(404, "golden-three detailed assets have not been prepared")
    return result

@app.get('/api/volume-one/drafts')
def volume_one_drafts():
    result = get_volume_one_candidate_dashboard(CURRENT_CONTEXT.project_id)
    if not result.get('drafts'):
        raise HTTPException(404, "volume-one candidate drafts have not been prepared")
    return result

@app.get('/api/volume-one/workflow')
def volume_one_workflow():
    result = get_volume_one_workflow_dashboard(CURRENT_CONTEXT.project_id)
    if not result.get('chapters'):
        raise HTTPException(404, "volume-one candidate workflow has not been prepared")
    return result

@app.put('/api/volume-one/drafts/{chapter}')
def update_volume_one_draft(chapter: int, payload: dict):
    try:
        return update_volume_one_candidate_draft(
            CURRENT_CONTEXT.project_id,
            chapter,
            str(payload.get('body', '')),
            str(payload.get('reviewer_id', '')),
            str(payload.get('note', '')),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.get('/api/author-feedback/status')
def author_feedback_pipeline_status():
    return author_feedback_status(CURRENT_CONTEXT.project_id)

@app.get('/api/output-metrics')
def output_metrics():
    """Candidate AI output statistics: word counts, generation timing records,
    engine benchmark, and snapshot delta for the active project dashboard."""
    return output_metrics_dashboard(CURRENT_CONTEXT.project_id)

@app.get('/api/adaptation-first')
def adaptation_first_status():
    return adaptation_first_dashboard(CURRENT_CONTEXT.project_id)

@app.get('/api/candidate-drafts/{chapter}/versions')
def candidate_versions(chapter: int):
    try:
        return list_candidate_versions(CURRENT_CONTEXT, chapter)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.get('/api/candidate-drafts/{chapter}/versions/compare')
def candidate_versions_compare(chapter: int, version: str):
    try:
        return compare_candidate_versions(CURRENT_CONTEXT, chapter, version, "current")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.get('/api/candidate-versions/overview')
def candidate_versions_overview():
    return versions_dashboard(CURRENT_CONTEXT)

@app.post('/api/candidate-drafts/{chapter}/restore')
def candidate_restore(chapter: int, payload: dict):
    try:
        return restore_candidate_draft(
            CURRENT_CONTEXT.project_id,
            chapter,
            str(payload.get('version_id', '')),
            str(payload.get('reviewer_id', '')),
            str(payload.get('note', '')),
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc

@app.post('/api/candidate-drafts/{chapter}/confirm')
def confirm_candidate_draft(chapter: int, payload: dict):
    try:
        return confirm_human_candidate_draft(
            CURRENT_CONTEXT.project_id,
            chapter,
            str(payload.get('reviewer_id', '')),
            str(payload.get('note', '')),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.post('/api/blueprint/generate')
def blueprint_generate():
    try:
        return generate_initial_blueprint(CURRENT_CONTEXT.project_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.post('/api/blueprint/select')
def blueprint_select(payload: dict):
    try:
        return select_volume(CURRENT_CONTEXT.project_id, int(payload.get('volume')), str(payload.get('reviewer_id', '')))
    except (TypeError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc

@app.post('/api/blueprint/advance')
def blueprint_advance():
    try:
        return advance_to_rough_outline(CURRENT_CONTEXT.project_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

@app.post('/api/sync-all')
def sync_all():
    """鍚屾鎵€鏈夋湭鍚屾绔犺妭"""
    unsynced = db.get_unsynced()
    results = [sync_chapter(ch) for ch in unsynced]
    succeeded = sum(1 for item in results if item.get('ok'))
    return {'ok': succeeded == len(results), 'synced': succeeded, 'results': results}

@app.post('/api/sync/{ch}')
def sync_chapter(ch: int):
    """鍚屾鍗曠珷"""
    path = CURRENT_CONTEXT.existing_chapter_file(ch)
    if not path.exists():
        return {'chapter': ch, 'ok': False, 'error': '章节不存在'}
    result = subprocess.run(
        [sys.executable, str(CURRENT_CONTEXT.scripts_dir / 'update_from_chapter.py'), str(path)],
        capture_output=True, text=True, timeout=60, encoding='utf-8', errors='replace',
        env={**os.environ, 'NOVEL_PROJECT_ID': CURRENT_CONTEXT.project_id,
             'NOVEL_PROJECT_ROOT': str(CURRENT_CONTEXT.project_root)},
    )
    if result.returncode != 0:
        return {'chapter': ch, 'ok': False,
                'error': (result.stderr or result.stdout or '同步失败')[-1000:],
                'returncode': result.returncode}
    db._mark_synced(ch)
    return {'chapter': ch, 'ok': True, 'output': result.stdout[-500:], 'returncode': result.returncode}

@app.get('/api/sync-status')
def sync_status():
    """Return synchronization status."""
    unsynced = db.get_unsynced()
    return {'unsynced_count': len(unsynced), 'unsynced': unsynced[:20]}

@app.get('/api/publish-dashboard')
def publish_dashboard():
    """鍙戝竷鐪嬫澘"""
    result = []
    for ch in range(1, min(201, 2001)):
        cf = db.get_chapter(ch)
        if cf:
            result.append(cf['summary'])
    return result

# 鍓嶇 SPA 鍏ュ彛
def _writing_dashboard_or_lock():
    if CURRENT_CONTEXT.layout == 'project-v2' and not _writing_access()['allowed']:
        return FileResponse(os.path.join(STATIC_DIR, 'writing-locked.html'), status_code=403)
    return FileResponse(os.path.join(STATIC_DIR, 'index.html'))

@app.get('/')
def index():
    if CURRENT_CONTEXT.layout == 'project-v2' and not _writing_access()['allowed']:
        return RedirectResponse('/blueprint', status_code=307)
    if CURRENT_CONTEXT.layout == 'project-v2':
        return FileResponse(os.path.join(STATIC_DIR, 'project-v2-writing.html'))
    return FileResponse(os.path.join(STATIC_DIR, 'index.html'))

@app.get('/index.html')
@app.get('/writing')
def writing_dashboard():
    if CURRENT_CONTEXT.layout == 'project-v2' and _writing_access()['allowed']:
        return FileResponse(os.path.join(STATIC_DIR, 'project-v2-writing.html'))
    return _writing_dashboard_or_lock()

@app.get('/workbench')
def workbench():
    if CURRENT_CONTEXT.layout == 'project-v2':
        if not _writing_access()['allowed']:
            return FileResponse(os.path.join(STATIC_DIR, 'writing-locked.html'), status_code=403)
        return FileResponse(os.path.join(STATIC_DIR, 'project-v2-workbench-pending.html'))
    return _writing_dashboard_or_lock()

@app.get('/blueprint')
def blueprint_page():
    return FileResponse(os.path.join(STATIC_DIR, 'blueprint.html'))

if __name__ == '__main__':
    port = 8765
    for value in sys.argv[1:]:
        try:
            port = int(value)
            break
        except ValueError:
            continue
    print(f"\n{'='*50}")
    print(f"  {CURRENT_CONTEXT.title} 写作工作台 v3.0 [{CURRENT_CONTEXT.project_id}]")
    print(f"  FastAPI backend on http://127.0.0.1:{port}")
    print(f"  API 鏂囨。: http://127.0.0.1:{port}/docs")
    print(f"{'='*50}\n")
    uvicorn.run(app, host='127.0.0.1', port=port, log_level='info')

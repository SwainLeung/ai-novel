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

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn
SCRIPTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'scripts'))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from project_context import list_projects, resolve_context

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
@app.get('/')
@app.get('/index.html')
def index():
    return FileResponse(os.path.join(STATIC_DIR, 'index.html'))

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

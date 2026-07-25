#!/usr/bin/env python3
"""
server.py — FastAPI 后端（替代旧的 dashboard_server.py）
启动: python server.py
API文档: http://127.0.0.1:8765/docs
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn

app = FastAPI(title='长生纪 — 写作工作台', version='2.0')

# 静态文件（前端）
STATIC_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount('/static', StaticFiles(directory=STATIC_DIR), name='static')

# API 路由
from api.chapters import router as chapters_router
from api.dashboard import router as dashboard_router
from api.world import router as world_router
from api.threads import router as threads_router

app.include_router(chapters_router)
app.include_router(dashboard_router)
app.include_router(world_router)
app.include_router(threads_router)

# 同步/发布 端点（简化为直接在 noveldb 上操作）
from noveldb import NovelDB
db = NovelDB()

@app.post('/api/sync-all')
def sync_all():
    """同步所有未同步章节"""
    unsynced = db.get_unsynced()
    count = 0
    for ch in unsynced:
        db._mark_synced(ch)
        count += 1
    return {'ok': True, 'synced': count}

@app.post('/api/sync/{ch}')
def sync_chapter(ch: int):
    """同步单章"""
    db._mark_synced(ch)
    return {'chapter': ch, 'ok': True}

@app.get('/api/sync-status')
def sync_status():
    """同步状态"""
    unsynced = db.get_unsynced()
    return {'unsynced_count': len(unsynced), 'unsynced': unsynced[:20]}

@app.get('/api/publish-dashboard')
def publish_dashboard():
    """发布看板"""
    result = []
    for ch in range(1, min(201, 2001)):
        cf = db.get_chapter(ch)
        if cf:
            result.append(cf['summary'])
    return result

# 前端 SPA 入口
@app.get('/')
@app.get('/index.html')
def index():
    return FileResponse(os.path.join(STATIC_DIR, 'index.html'))

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"\n{'='*50}")
    print(f"  长生纪 写作工作台 v2.0")
    print(f"  FastAPI backend on http://127.0.0.1:{port}")
    print(f"  API 文档: http://127.0.0.1:{port}/docs")
    print(f"{'='*50}\n")
    uvicorn.run(app, host='127.0.0.1', port=port, log_level='info')

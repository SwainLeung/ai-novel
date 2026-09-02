#!/usr/bin/env python3
"""Static contract checks for the project-v2 writing-entry gate."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "build" / "dashboard" / "server.py"
BLUEPRINT = ROOT / "build" / "dashboard" / "blueprint.html"
LOCKED = ROOT / "build" / "dashboard" / "writing-locked.html"
WRITING = ROOT / "build" / "dashboard" / "project-v2-writing.html"


def test_project_v2_dashboard_requires_selected_volume_for_writing() -> None:
    server = SERVER.read_text(encoding="utf-8-sig")
    blueprint = BLUEPRINT.read_text(encoding="utf-8-sig")
    locked = LOCKED.read_text(encoding="utf-8-sig")
    writing = WRITING.read_text(encoding="utf-8-sig")
    assert "@app.get('/api/writing-access')" in server
    assert "@app.get('/api/writing-plan')" in server
    assert "@app.get('/api/volume-readiness')" in server
    assert "@app.get('/api/golden-three')" in server
    assert "@app.get('/api/golden-three/dashboard')" in server
    assert "@app.get('/api/volume-one/drafts')" in server
    assert "@app.get('/api/volume-one/workflow')" in server
    assert "@app.put('/api/volume-one/drafts/{chapter}')" in server
    assert "@app.get('/writing')" in server
    assert "@app.get('/workbench')" in server
    assert "RedirectResponse('/blueprint', status_code=307)" in server
    assert "writing-locked.html" in server
    assert "project-v2-writing.html" in server
    assert "project-v2-workbench-pending.html" in server
    assert "world_building" in blueprint
    assert "进入写作 Dashboard" in blueprint
    assert blueprint.index('id="reviewer"') < blueprint.index('id="volumes"')
    assert "$('advance').disabled=!s" in blueprint
    assert "candidate / not_canon" in locked
    assert "draftList" in writing
    assert "/api/writing-plan" in writing
    assert "/api/volume-readiness" in writing
    assert "/api/golden-three" in writing
    assert "/api/volume-one/workflow" in writing
    assert 'id="draftList"' in writing
    assert 'id="draftEditor"' in writing
    assert "Readiness → 详细粗纲 → 候选草稿" in writing
    assert "legacyWorkflow" in writing
    assert "/api/hitl/chapters/${chapter.chapter}/readiness" in writing
    assert "/api/volume-one/drafts/${packet.chapter}" in writing


if __name__ == "__main__":
    test_project_v2_dashboard_requires_selected_volume_for_writing()
    print("dashboard_blueprint_entry=PASS")

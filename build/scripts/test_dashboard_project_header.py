#!/usr/bin/env python3
"""Ensure the shared Dashboard frontend does not hard-code a legacy project identity."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "build" / "dashboard" / "index.html"


def test_dashboard_header_loads_current_project() -> None:
    source = INDEX.read_text(encoding="utf-8-sig")
    assert 'id="projectTitle"' in source
    assert 'id="projectSubtitle"' in source
    assert "api('/api/project/current')" in source
    assert "loadCurrentProject()" in source
    assert "苟在异界长生久视" not in source
    assert "不杀人·诛心·时间跳跃·弄拙成巧" not in source


if __name__ == "__main__":
    test_dashboard_header_loads_current_project()
    print("dashboard_project_header=PASS")

#!/usr/bin/env python3
"""Prepare peer dashboard runtime metadata for one isolated project-v2 novel."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from project_context import list_projects, resolve_context


PORT_BASE = 8767
SCHEMA_VERSION = "project-dashboard-runtime-v1"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def runtime_path(context: Any) -> Path:
    return Path(context.workspace_dir) / f"{context.project_id}__dashboard-runtime.json"


def database_path(context: Any) -> Path:
    return Path(context.workspace_dir) / f"{context.project_id}__dashboard-db.json"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _assigned_ports() -> set[int]:
    ports: set[int] = set()
    for project in list_projects():
        if project.get("layout") != "project-v2" or project.get("project_id") == "workspace-default":
            continue
        context = resolve_context(str(project["project_id"]))
        value = _read_json(runtime_path(context))
        port = value.get("port")
        if isinstance(port, int):
            ports.add(port)
    return ports


def _allocate_port(context: Any) -> int:
    existing = _read_json(runtime_path(context)).get("port")
    if isinstance(existing, int) and existing >= PORT_BASE:
        return existing
    used = _assigned_ports()
    for port in range(PORT_BASE, PORT_BASE + 500):
        if port not in used:
            return port
    raise RuntimeError("no available project dashboard port in reserved range")


def prepare_project_dashboard(project_id: str, *, port: int | None = None) -> dict[str, Any]:
    context = resolve_context(project_id)
    record = next((item for item in list_projects() if item.get("project_id") == context.project_id), {})
    if record.get("status") != "active":
        raise ValueError("peer project dashboard requires an active registered novel")
    if context.layout != "project-v2" or context.project_id == "workspace-default":
        raise ValueError("peer project dashboard requires an active project-v2 novel")
    selected_port = port or _allocate_port(context)
    if not 1024 <= selected_port <= 65535:
        raise ValueError("port must be between 1024 and 65535")
    stores = {
        "chapters": str(context.chapters_dir),
        "world": str(context.world_file),
        "characters": str(context.characters_file),
        "planning": str(context.pages_dir),
        "workflow": str(context.workflow_file),
        "memory": str(context.memory_bank_file),
        "stats": str(context.stats_dir),
        "exports": str(context.exports_dir),
        "published": str(context.published_file),
    }
    database = {
        "schema_version": "project-noveldb-mapping-v1",
        "project_id": context.project_id,
        "layout": context.layout,
        "backend": "NovelDB project-v2 file mapping",
        "stores": stores,
        "isolation": "All dashboard reads and writes resolve through this project context only.",
        "updated_at": _now(),
    }
    _write_json(database_path(context), database)
    runtime = {
        "schema_version": SCHEMA_VERSION,
        "project_id": context.project_id,
        "project_root": str(context.project_root),
        "port": selected_port,
        "dashboard_url": f"http://127.0.0.1:{selected_port}/writing",
        "desktop_launcher": str((Path(__file__).resolve().parents[1] / "dashboard" / "start_project_dashboard.ps1")),
        "desktop_shortcut_name": f"AI Novel - {context.project_id} Dashboard.lnk",
        "server_entrypoint": "build/dashboard/server.py",
        "database_ref": str(database_path(context)),
        "status": "prepared",
        "updated_at": _now(),
    }
    _write_json(runtime_path(context), runtime)
    return {"runtime": runtime, "database": database}


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare isolated project-v2 dashboard runtime")
    parser.add_argument("command", choices=["prepare", "show"])
    parser.add_argument("project_id")
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare_project_dashboard(args.project_id, port=args.port)
    else:
        context = resolve_context(args.project_id)
        result = {"runtime": _read_json(runtime_path(context)), "database": _read_json(database_path(context))}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

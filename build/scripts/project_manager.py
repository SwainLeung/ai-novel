#!/usr/bin/env python3
"""Create, list, and inspect isolated novel projects."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from project_context import list_projects, register_project, resolve_context


def main() -> int:
    parser = argparse.ArgumentParser(description="Multi-novel project registry")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="create a new isolated novel project")
    init.add_argument("project_id")
    init.add_argument("--name", required=True)
    init.add_argument("--title")
    init.add_argument("--genre", default="未定义类型")
    init.add_argument("--theme", default="")
    show = sub.add_parser("show")
    show.add_argument("project_id")
    audit = sub.add_parser("audit", help="audit one project's structure and naming")
    audit.add_argument("project_id", nargs="?")
    sub.add_parser("list")
    args = parser.parse_args()

    if args.command == "init":
        context = register_project(
            args.project_id,
            args.name,
            title=args.title,
            genre=args.genre,
            theme=args.theme,
        )
        print(json.dumps(context.describe(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "show":
        print(json.dumps(resolve_context(args.project_id).describe(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "audit":
        from project_structure import audit_all, audit_project
        result = audit_project(args.project_id) if args.project_id else audit_all()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if not result.get("issues") and not result.get("orphaned") else 1
    print(json.dumps(list_projects(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

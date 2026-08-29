#!/usr/bin/env python3
"""Normalize imported clues into a review-only idea-element bundle."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from idea_elements import normalize_import_bundle
from nwd_utils import atomic_write_json
from project_context import resolve_context


def main() -> int:
    parser = argparse.ArgumentParser(description="导入线索并生成可组合的思路要素候选包")
    parser.add_argument("input", type=Path, help="输入 JSON：source/clues/elements")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--source-id", default="import")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    bundle = normalize_import_bundle(payload, source_id=args.source_id)
    context = resolve_context(args.project_id, project_root=args.project_root)
    output = args.output
    if output is None:
        if context.canonical_naming:
            output = context.workspace_dir / f"{context.project_id}__import-candidates.json"
        else:
            output = context.workspace_dir / "import-candidates.json"
    atomic_write_json(output, bundle)
    print(json.dumps({"status": bundle["validation"]["status"], "output": str(output), "validation": bundle["validation"]}, ensure_ascii=False, indent=2))
    return 0 if bundle["validation"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())


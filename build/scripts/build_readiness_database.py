#!/usr/bin/env python3
"""Prepare or generate the persistent AI Readiness database outside Dashboard."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from human_writing_readiness import mark_generation_failed, prepare_readiness_database
from legacy_content_registry import load_registry
from project_context import resolve_context
from agent_governance import append_event, operation_lock, recover_stale_operation_lock, write_operation_status


def _parse_chapters(value: str | None, contexts: dict[str, dict]) -> list[int]:
    if not value:
        return sorted(int(key) for key in contexts if str(key).isdigit())
    selected: set[int] = set()
    for item in value.split(","):
        if "-" in item:
            start, end = (int(part) for part in item.split("-", 1))
            selected.update(range(min(start, end), max(start, end) + 1))
        elif item.strip():
            selected.add(int(item))
    return sorted(selected)


def main() -> int:
    parser = argparse.ArgumentParser(description="独立构建 AI Readiness 持久化数据库")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--chapters", help="例如 1-30,42；省略时准备全部已索引章节")
    parser.add_argument("--generate", action="store_true", help="调用 AI 为 pending 记录生成 Readiness")
    parser.add_argument("--recover-stale-lock", action="store_true", help="显式归档已退出 PID 留下的同项目陈旧锁后继续")
    args = parser.parse_args()
    context = resolve_context(args.project_id, project_root=args.project_root)
    registry = load_registry(context)
    all_contexts = registry.get("source_contexts", {})
    chapter_numbers = _parse_chapters(args.chapters, all_contexts)
    source_contexts = {str(chapter): all_contexts[str(chapter)] for chapter in chapter_numbers if str(chapter) in all_contexts}
    run_id = f"readiness-build-{int(time.time())}"
    if args.recover_stale_lock:
        recovery = recover_stale_operation_lock(context, "readiness-database-build")
        if recovery["recovered"]:
            print(json.dumps({"lock_recovery": recovery}, ensure_ascii=False))
    with operation_lock(context, "readiness-database-build"):
        result = prepare_readiness_database(context, source_contexts)
        result["selected_chapters"] = chapter_numbers
        result["generated"] = 0
        result["failed"] = []
        append_event(context, operation="readiness-database-build", status="started", run_id=run_id, details={"selected": len(chapter_numbers), "generate": args.generate})
        write_operation_status(context, operation="readiness-database-build", run_id=run_id, status="running", progress={"selected": len(chapter_numbers), "generated": 0, "failed": 0})
        if args.generate:
            from workflow_pipeline import configure_context, propose_ai_readiness

            configure_context(context.project_id, context.project_root)
            from human_writing_readiness import _load, readiness_path

            for position, chapter in enumerate(chapter_numbers, start=1):
                data = _load(readiness_path(context))
                record = data.get("chapters", {}).get(str(chapter), {})
                if isinstance(record.get("proposal"), dict):
                    continue
                source_context = source_contexts.get(str(chapter), {})
                last_error = None
                for attempt in range(1, 4):
                    try:
                        propose_ai_readiness(chapter, "readiness-agent", str(source_context.get("intent") or f"为第{chapter}章生成写作 Readiness"))
                        result["generated"] += 1
                        append_event(context, operation="readiness-database-build", status="generated", run_id=run_id, details={"chapter": chapter, "attempt": attempt})
                        last_error = None
                        break
                    except (RuntimeError, ValueError) as exc:
                        last_error = exc
                        if attempt < 3:
                            time.sleep(attempt)
                if last_error is not None:
                    mark_generation_failed(context, chapter, str(last_error))
                    result["failed"].append({"chapter": chapter, "error": str(last_error)})
                    append_event(context, operation="readiness-database-build", status="failed", run_id=run_id, details={"chapter": chapter, "error": str(last_error)})
                write_operation_status(context, operation="readiness-database-build", run_id=run_id, status="running", progress={"selected": len(chapter_numbers), "processed": position, "generated": result["generated"], "failed": len(result["failed"])})
        final_status = "completed" if not result["failed"] else "completed_with_errors"
        write_operation_status(context, operation="readiness-database-build", run_id=run_id, status=final_status, progress={"selected": len(chapter_numbers), "generated": result["generated"], "failed": len(result["failed"])})
        append_event(context, operation="readiness-database-build", status=final_status, run_id=run_id, details={"generated": result["generated"], "failed": len(result["failed"])})
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not result["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

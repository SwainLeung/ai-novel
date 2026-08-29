#!/usr/bin/env python3
"""Batch repair selected chapter failures, with backups and re-evaluation.

Default scope is intentionally targeted:

* all current word-count failures;
* all current Anti-AI BLOCKED chapters;
* missing opening hooks in the first 30 logical chapters.

Use ``--all-hooks`` only when a human has accepted the larger content-change
surface.  The script never deletes source chapters and writes a JSON audit log.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from chapter_quality_guard import (
    assess_body,
    load_plan,
    read_nwd_body,
    repair_body,
    write_nwd_body,
)
from nwd_utils import atomic_write_text, iter_chapter_files, parse_chapter_range
from project_context import resolve_context


CONTEXT = resolve_context()
ROOT = CONTEXT.project_root
BUILD_DIR = ROOT / "build"
CHAPTERS_DIR = CONTEXT.chapters_dir
MANIFEST_FILE = CONTEXT.manifest_file
STATS_DIR = CONTEXT.stats_dir
REPAIR_DIR = CONTEXT.repair_dir


def configure_context(project_id=None, project_root=None):
    global CONTEXT, ROOT, BUILD_DIR, CHAPTERS_DIR, MANIFEST_FILE, STATS_DIR, REPAIR_DIR
    CONTEXT = resolve_context(project_id, project_root=project_root)
    ROOT = CONTEXT.project_root
    BUILD_DIR = ROOT / "build"
    CHAPTERS_DIR = CONTEXT.chapters_dir
    MANIFEST_FILE = CONTEXT.manifest_file
    STATS_DIR = CONTEXT.stats_dir
    REPAIR_DIR = CONTEXT.repair_dir

BASE_URL = os.environ.get("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1").rstrip("/")
MODEL = os.environ.get("AGNES_MODEL", "agnes-2.0-flash")
REQUEST_TIMEOUT = int(os.environ.get("AGNES_REQUEST_TIMEOUT", "240"))
MAX_ATTEMPTS = int(os.environ.get("AGNES_MAX_API_ATTEMPTS", "4"))


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


load_env_file(Path.home() / ".hermes" / ".env")
API_KEY = os.environ.get("AGNES_API_KEY", "")


def api_call(messages: list[dict[str, str]], max_tokens: int = 6000, temperature: float = 0.5) -> str:
    if not API_KEY:
        raise RuntimeError("AGNES_API_KEY 未配置，无法自动修复。")
    payload = json.dumps({
        "model": MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
    )
    last_error: Exception | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                data = json.loads(response.read().decode("utf-8"))
            return str(data["choices"][0]["message"]["content"])
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt + 1 < MAX_ATTEMPTS:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"模型调用失败：{last_error}")


def chapter_number(path: Path) -> int:
    match = re.match(r"^ch(\d+)", path.name.lower())
    return int(match.group(1)) if match else 0


def load_report(path: Path) -> dict:
    report_path = STATS_DIR / f"{path.stem}_quality.json"
    if not report_path.exists():
        return {}
    try:
        return json.loads(report_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def is_target(path: Path, report: dict, first_hooks: int, all_hooks: bool, risk_above: int) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if report.get("workflow_status") == "blocked":
        reasons.append("workflow_blocked")
    if not report.get("word_count_gate", {}).get("passed", True):
        reasons.append("word_count")
    if report.get("anti_ai_review_gate", {}).get("gate") == "BLOCKED":
        reasons.append("anti_ai_blocked")
    risk_score = int(report.get("anti_ai_review_gate", {}).get("risk_score") or 0)
    if risk_above > 0 and risk_score > risk_above:
        reasons.append(f"risk_score>{risk_above}")
    missing_hook = any(issue.get("category") == "missing_hook" for issue in report.get("issues", []))
    number = chapter_number(path)
    if missing_hook and (all_hooks or (first_hooks and number <= first_hooks)):
        reasons.append("opening_hook")
    return bool(reasons), reasons


def repair_one(path: Path, plan: dict, reasons: list[str], backup_dir: Path) -> dict:
    before_body = read_nwd_body(path)
    before = assess_body(before_body)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / path.name
    shutil.copy2(path, backup_path)
    force_hook = "opening_hook" in reasons
    try:
        after_body, actions, after = repair_body(
            chapter_number(path),
            before_body,
            plan,
            api_call,
            force_hook=force_hook,
            force_persona=any(reason.startswith("risk_score>") for reason in reasons),
            target_risk=25,
            max_rounds=3,
        )
        changed = after_body.strip() != before_body.strip()
        if changed:
            temp_path = path.with_suffix(path.suffix + ".repair.tmp")
            atomic_write_text(temp_path, path.read_text(encoding="utf-8"))
            write_nwd_body(temp_path, after_body)
            os.replace(temp_path, path)
        return {
            "chapter_key": path.stem,
            "reasons": reasons,
            "changed": changed,
            "actions": actions,
            "before": before,
            "after": after,
            "backup": str(backup_path),
        }
    except Exception as exc:
        return {
            "chapter_key": path.stem,
            "reasons": reasons,
            "changed": False,
            "actions": [],
            "before": before,
            "error": str(exc),
            "backup": str(backup_path),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="批量修复章节硬门禁问题")
    parser.add_argument("--chapters", help="章节范围，例如 1-300")
    parser.add_argument("--first-hooks", type=int, default=30, help="优先修复前 N 章的开头钩子，默认 30")
    parser.add_argument("--all-hooks", action="store_true", help="把所有缺钩子章节加入自动修复")
    parser.add_argument("--risk-above", type=int, default=0, help="自动优化 risk_score 高于该值的分集")
    parser.add_argument("--workers", type=int, default=3, help="并发模型请求数，默认 3")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)

    selected = parse_chapter_range(args.chapters)
    paths = iter_chapter_files(CHAPTERS_DIR, selected)
    targets: list[tuple[Path, dict, list[str]]] = []
    for path in paths:
        report = load_report(path)
        target, reasons = is_target(path, report, args.first_hooks, args.all_hooks, args.risk_above)
        if target:
            targets.append((path, load_plan(MANIFEST_FILE, chapter_number(path)), reasons))

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = REPAIR_DIR / "backups" / run_id
    audit_path = REPAIR_DIR / f"repair_{run_id}.json"
    print(f"目标章节/分集：{len(targets)}，并发：{max(1, min(args.workers, 3))}")
    print(f"备份目录：{backup_dir}")
    if not targets:
        print("没有发现符合当前修复范围的章节。")
        return 0

    results: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 3))) as executor:
        futures = [executor.submit(repair_one, path, plan, reasons, backup_dir) for path, plan, reasons in targets]
        for future in concurrent.futures.as_completed(futures):
            result = future.result()
            results.append(result)
            label = result["chapter_key"]
            if result.get("error"):
                print(f"  ✗ {label}: {result['error']}", flush=True)
            else:
                print(
                    f"  {'✓' if result.get('changed') else '·'} {label}: "
                    f"{','.join(result.get('actions', [])) or 'no_change'}",
                    flush=True,
                )

    results.sort(key=lambda item: item["chapter_key"])
    audit = {
        "generated_at": datetime.now().isoformat(),
        "scope": args.chapters or "all",
        "first_hooks": args.first_hooks,
        "all_hooks": args.all_hooks,
        "risk_above": args.risk_above,
        "target_count": len(targets),
        "changed_count": sum(1 for item in results if item.get("changed")),
        "error_count": sum(1 for item in results if item.get("error")),
        "backup_dir": str(backup_dir),
        "results": results,
    }
    REPAIR_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_text(audit_path, json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
    print(f"修复完成：changed={audit['changed_count']}，errors={audit['error_count']}")
    print(f"审计报告：{audit_path}")
    return 1 if audit["error_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

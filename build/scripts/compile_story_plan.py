#!/usr/bin/env python3
"""将章节粗纲编译为写作前可校验的计划清单。

目标不是替作者临时发明剧情，而是把已有卷纲、章节表和伏笔表合并成
一个有范围、有顺序、有回收节点的 canonical manifest。续写脚本只允许
使用 status=ready 的 manifest，避免写到没有提前规划的章节。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from entity_outline_contract import ensure_entity_contract, validate_entity_contract
from manifest_contract import (
    MANIFEST_SCHEMA_VERSION,
    build_manifest_contract,
)
from project_context import resolve_context


CONTEXT = resolve_context()
ROOT = CONTEXT.project_root
BUILD_DIR = ROOT / "build"
ARC_FILE = CONTEXT.arc_file
THREAD_FILE = CONTEXT.thread_file
VOLUME_FILE = CONTEXT.volume_file
MANIFEST_FILE = Path(os.environ.get("STORY_PLAN_MANIFEST_FILE", str(CONTEXT.manifest_file)))
LEDGER_FILE = Path(os.environ.get("STORY_PLAN_LEDGER_FILE", str(CONTEXT.ledger_file)))
FULL_PLAN_FILE = CONTEXT.full_plan_file

PLAN_CANDIDATES = (
    FULL_PLAN_FILE,
    ROOT / "docs" / "story-plan.md",
    ROOT / "docs" / "arcs" / "arc-1" / "chapter-plan.md",
    ROOT / "docs" / "arcs" / "arc-1" / "part2-ch101-200-plan.md",
    ROOT / "build" / "pages" / "chapter-plan.md",
    ROOT / "drafts" / "chapter-plan.md",
    ROOT / "drafts" / "part2-ch101-200-plan.md",
)

PLAN_RISK_PATTERNS = (
    ("sudden_power", re.compile(r"突然(?:获得|觉醒|变强|领悟)")),
    ("forced_turn", re.compile(r"强行(?:反转|解释|洗白|降智)")),
    ("empty_padding", re.compile(r"(?:继续推进剧情|局势更加复杂|为后续埋下伏笔)")),
    ("unmotivated_choice", re.compile(r"无(?:理由|缘无故)(?:地)?(?:答应|背叛|离开|出手)")),
)


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def configure_context(project_id: str | None = None, project_root: str | Path | None = None) -> None:
    """Rebind module paths after CLI project selection."""
    global CONTEXT, ROOT, BUILD_DIR, ARC_FILE, THREAD_FILE, VOLUME_FILE
    global MANIFEST_FILE, LEDGER_FILE, FULL_PLAN_FILE, PLAN_CANDIDATES
    CONTEXT = resolve_context(project_id, project_root=project_root)
    os.environ["NOVEL_PROJECT_ID"] = CONTEXT.project_id
    os.environ["NOVEL_PROJECT_ROOT"] = str(CONTEXT.project_root)
    ROOT = CONTEXT.project_root
    BUILD_DIR = ROOT / "build"
    ARC_FILE = CONTEXT.arc_file
    THREAD_FILE = CONTEXT.thread_file
    VOLUME_FILE = CONTEXT.volume_file
    MANIFEST_FILE = Path(os.environ.get("STORY_PLAN_MANIFEST_FILE", str(CONTEXT.manifest_file)))
    LEDGER_FILE = Path(os.environ.get("STORY_PLAN_LEDGER_FILE", str(CONTEXT.ledger_file)))
    FULL_PLAN_FILE = CONTEXT.full_plan_file
    PLAN_CANDIDATES = (
        FULL_PLAN_FILE,
        ROOT / "docs" / "story-plan.md",
        ROOT / "docs" / "arcs" / "arc-1" / "chapter-plan.md",
        ROOT / "docs" / "arcs" / "arc-1" / "part2-ch101-200-plan.md",
        ROOT / "build" / "pages" / "chapter-plan.md",
        ROOT / "drafts" / "chapter-plan.md",
        ROOT / "drafts" / "part2-ch101-200-plan.md",
    )
    try:
        import world_model_adapter
        world_model_adapter.configure_context(project_id, project_root)
    except ImportError:
        pass


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _source_hash(paths: Iterable[Path]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(str(path.relative_to(ROOT)).encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def find_plan_file() -> Path:
    configured = os.environ.get("STORY_PLAN_FILE", "").strip()
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            path = ROOT / path
        if path.exists():
            return path.resolve()
        raise FileNotFoundError(f"STORY_PLAN_FILE 不存在：{path}")
    for path in PLAN_CANDIDATES:
        if path.exists():
            return path
    raise FileNotFoundError("未找到章节粗纲 Markdown 文件")


def parse_markdown_plan(path: Path) -> Dict[int, Dict[str, Any]]:
    rows: Dict[int, Dict[str, Any]] = {}
    section = ""
    pattern = re.compile(
        r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$"
    )
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("##"):
            section = line.lstrip("#").strip()
        match = pattern.match(line)
        if not match:
            continue
        chapter = int(match.group(1))
        rows[chapter] = {
            "chapter": chapter,
            "title": match.group(2).strip(),
            "type": match.group(3).strip(),
            "core": match.group(4).strip(),
            "hook": match.group(5).strip(),
            "section": section,
            "source": str(path.relative_to(ROOT)).replace("\\", "/"),
        }
    return rows


def parse_plan_source(path: Path) -> Dict[int, Dict[str, Any]]:
    if path.suffix.lower() == ".json":
        document = _read_json(path, {})
        rows: Dict[int, Dict[str, Any]] = {}
        for item in document.get("chapters", []) if isinstance(document, dict) else []:
            if not isinstance(item, dict) or item.get("chapter") is None:
                continue
            chapter = int(item["chapter"])
            rows[chapter] = dict(item)
            rows[chapter]["source"] = str(path.relative_to(ROOT)).replace("\\", "/")
        return rows
    return parse_markdown_plan(path)


def arc_chapter_plans(arc: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
    rows: Dict[int, Dict[str, Any]] = {}
    for volume in arc.get("volumes", []):
        for part in volume.get("parts", []):
            for item in part.get("chapter_plans", []) or []:
                if not isinstance(item, dict) or item.get("ch") is None:
                    continue
                chapter = int(item["ch"])
                rows[chapter] = {
                    "chapter": chapter,
                    "title": item.get("title_suggestion", ""),
                    "type": item.get("plot_type", ""),
                    "core": "；".join(
                        str(scene.get("content_hint", ""))
                        for scene in item.get("scenes", [])
                        if isinstance(scene, dict)
                    ),
                    "hook": str(item.get("chapter_hook", item.get("hook", ""))),
                    "word_target": item.get("word_target"),
                    "tension_target": item.get("tension_target"),
                    "source": "build/pages/arc-outline.json",
                }
    return rows


def chapter_text(row: Dict[str, Any]) -> str:
    return " ".join(str(row.get(key, "")) for key in ("title", "type", "core", "hook"))


def chapter_references(text: str) -> List[int]:
    values = {int(value) for value in re.findall(r"\bch\s*0*(\d{1,4})\b", text, re.IGNORECASE)}
    return sorted(values)


def _thread_milestones(thread: Dict[str, Any]) -> List[Dict[str, Any]]:
    milestones: List[Dict[str, Any]] = []
    if thread.get("first_hint_chapter") is not None:
        milestones.append({"kind": "first_hint", "chapter": int(thread["first_hint_chapter"])})
    for chapter in thread.get("development_chapters", []) or []:
        milestones.append({"kind": "development", "chapter": int(chapter)})
    if thread.get("revelation_chapter") is not None:
        milestones.append({"kind": "revelation", "chapter": int(thread["revelation_chapter"])})
    if thread.get("closure_chapter") is not None:
        milestones.append({"kind": "closure", "chapter": int(thread["closure_chapter"])})
    return milestones


def build_ledger(threads: List[Dict[str, Any]], chapters: Dict[int, Dict[str, Any]], start: int, end: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    ledger: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    for thread in threads:
        milestones = _thread_milestones(thread)
        numbers = [item["chapter"] for item in milestones]
        if numbers != sorted(numbers):
            errors.append({
                "category": "thread_order",
                "thread": thread.get("id", ""),
                "message": "伏笔节点顺序倒置：" + repr(numbers),
            })
        if any(number < 1 or number > 2000 for number in numbers):
            errors.append({
                "category": "thread_range",
                "thread": thread.get("id", ""),
                "message": "伏笔节点超出全书 1-2000 章范围",
            })

        planned_touch_chapters: List[int] = []
        thread_id = str(thread.get("id", ""))
        name = str(thread.get("name", ""))
        name_terms = [term for term in re.findall(r"[\u4e00-\u9fff]{2,}", name) if len(term) >= 2]
        for chapter, row in chapters.items():
            text = chapter_text(row)
            if thread_id and thread_id in text:
                planned_touch_chapters.append(chapter)
                continue
            if any(term in text for term in name_terms[:3]):
                planned_touch_chapters.append(chapter)

        ledger.append({
            "id": thread.get("id"),
            "name": name,
            "importance": thread.get("importance"),
            "status": thread.get("status", "planned"),
            "milestones": milestones,
            "planned_touch_chapters": sorted(set(planned_touch_chapters)),
            "description": thread.get("description", ""),
            "expected_twist": thread.get("expected_twist", ""),
        })
    return ledger, errors


def compile_plan(start: int, end: int) -> Dict[str, Any]:
    if start > end:
        raise ValueError("start 不能大于 end")

    plan_file = find_plan_file()
    source_document = _read_json(plan_file, {}) if plan_file.suffix.lower() == ".json" else {}
    source_targets = {}
    if isinstance(source_document, dict):
        source_targets = {
            key: source_document.get(key)
            for key in ("trial_range", "trial_contract")
            if source_document.get(key) is not None
        }
    arc = _read_json(ARC_FILE, {})
    threads_doc = _read_json(THREAD_FILE, {})
    volume = _read_json(VOLUME_FILE, {})
    try:
        from world_model_adapter import load_model
        world_model = load_model()
    except (ImportError, OSError, ValueError):
        world_model = {}
    source_rows = parse_plan_source(plan_file)
    arc_rows = arc_chapter_plans(arc)

    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    chapters: Dict[int, Dict[str, Any]] = {}
    duplicate_titles: Dict[str, List[int]] = {}
    duplicate_semantic_titles: Dict[str, List[int]] = {}

    for chapter in range(start, end + 1):
        row = dict(arc_rows.get(chapter, {}))
        row.update(source_rows.get(chapter, {}))
        if not row:
            errors.append({"category": "missing_chapter_plan", "chapter": chapter, "message": "没有章节粗纲"})
            continue
        row["chapter"] = chapter
        missing = [key for key in ("title", "type", "core", "hook") if not str(row.get(key, "")).strip()]
        if missing:
            errors.append({
                "category": "incomplete_chapter_plan",
                "chapter": chapter,
                "message": "缺少字段：" + ", ".join(missing),
            })
        title = str(row.get("title", "")).strip()
        if title:
            duplicate_titles.setdefault(title, []).append(chapter)
            # 允许不同文件编码/导出格式使用 ·、- 或其他非字母数字分隔符，
            # 但只要末尾是四位章节号，就必须比较去编号后的语义标题。
            semantic_title = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]\d{4}$", "", title).strip()
            duplicate_semantic_titles.setdefault(semantic_title, []).append(chapter)
        text = chapter_text(row)
        for ref in chapter_references(text):
            if ref > 2000:
                errors.append({
                    "category": "invalid_chapter_reference",
                    "chapter": chapter,
                    "reference": ref,
                    "message": "引用了超出全书范围的章节",
                })
        for risk_id, risk_pattern in PLAN_RISK_PATTERNS:
            if risk_pattern.search(text):
                errors.append({
                    "category": "plan_risk_pattern",
                    "chapter": chapter,
                    "risk": risk_id,
                    "message": f"粗纲出现高风险表达：{risk_pattern.pattern}",
                })
        chapters[chapter] = row

    for title, chapter_numbers in duplicate_titles.items():
        if len(chapter_numbers) > 1:
            errors.append({
                "category": "duplicate_title",
                "chapters": chapter_numbers,
                "message": f"章节标题重复，必须扩充差异化：{title}",
            })
    for title, chapter_numbers in duplicate_semantic_titles.items():
        if title and len(chapter_numbers) > 1:
            errors.append({
                "category": "duplicate_semantic_title",
                "chapters": chapter_numbers,
                "message": f"去掉章节号后标题仍重复，必须增加事件/动作/结果差异：{title}",
            })

    threads = [item for item in threads_doc.get("threads", []) if isinstance(item, dict)]
    ledger, ledger_errors = build_ledger(threads, chapters, start, end)
    errors.extend(ledger_errors)

    # 将本章必须触碰的伏笔节点写入章节任务，供 writer prompt 直接消费。
    for chapter, row in chapters.items():
        obligations = []
        for thread in ledger:
            milestones = [
                item["kind"]
                for item in thread["milestones"]
                if item["chapter"] == chapter
            ]
            if milestones:
                obligations.append({
                    "thread_id": thread["id"],
                    "thread_name": thread["name"],
                    "milestones": milestones,
                    "expected_twist": thread["expected_twist"],
                })
        row["thread_obligations"] = obligations
        row["future_reveal_boundaries"] = [
            {
                "thread_id": thread["id"],
                "thread_name": thread["name"],
                "revelation_chapter": next(
                    (
                        item["chapter"]
                        for item in thread["milestones"]
                        if item["kind"] == "revelation"
                    ),
                    None,
                ),
            }
            for thread in ledger
            if any(
                item["kind"] == "revelation" and item["chapter"] > chapter
                for item in thread["milestones"]
            )
        ]
        normalized = ensure_entity_contract(row, world_model)
        row.clear()
        row.update(normalized)
        entity_validation = validate_entity_contract(
            row,
            world_model,
            explicit=row.get("state_delta") == "explicit",
        )
        errors.extend(entity_validation["errors"])
        warnings.extend(entity_validation["warnings"])

    if not chapters:
        errors.append({"category": "empty_plan", "message": "规划范围内没有可用章节"})

    source_paths = [plan_file, ARC_FILE, THREAD_FILE, VOLUME_FILE]
    source_paths = [path for path in source_paths if path.exists()]
    manifest = {
        **build_manifest_contract(source_targets),
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "status": "ready" if not errors else "blocked",
        "scope": {"start": start, "end": end, "chapter_count": end - start + 1},
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_hash": _source_hash(source_paths),
        "sources": [str(path.relative_to(ROOT)).replace("\\", "/") for path in source_paths],
        "chapters": [chapters[number] for number in sorted(chapters)],
        "foreshadowing_ledger": ledger,
        "validation": {
            "error_count": len(errors),
            "warning_count": len(warnings),
            "errors": errors,
            "warnings": warnings,
        },
        "planning_contract": {
            "must_have_before_writing": [
                "title", "type", "core", "hook", "temporal_anchor",
                "entity_refs", "entity_changes", "event_impacts",
            ],
            "must_preserve": [
                "character_state", "causal_chain", "thread_touches",
                "future_reveal_boundary", "entity_state_before_after",
                "relation_changes", "entity_visibility",
            ],
            "blocking_policy": "任何章节缺少粗纲、伏笔顺序错误或高风险规划表达时停止写作",
            "entity_ontology_policy": (
                "新粗纲必须显式提供实体状态变化；旧粗纲可 legacy_inferred 兼容运行，"
                "但不得把推断字段标记为已确认 canon。"
            ),
            "manifest_paradigm": "entity_state_graph",
            "manifest_schema": MANIFEST_SCHEMA_VERSION,
        },
    }
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="编译并校验小说章节粗纲与伏笔账本")
    parser.add_argument("--start", type=int, default=101)
    parser.add_argument("--end", type=int, default=200)
    parser.add_argument("--write", action="store_true", help="写入 story-plan-manifest.json 与伏笔账本")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--project-id")
    parser.add_argument("--project-root", type=Path)
    args = parser.parse_args()
    configure_context(args.project_id, args.project_root)

    manifest = compile_plan(args.start, args.end)
    if args.write:
        _write_json(MANIFEST_FILE, manifest)
        _write_json(LEDGER_FILE, {
            "schema_version": "v1.0.0",
            "scope": manifest["scope"],
            "generated_at": manifest["generated_at"],
            "source_hash": manifest["source_hash"],
            "threads": manifest["foreshadowing_ledger"],
            "validation": manifest["validation"],
        })

    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    else:
        validation = manifest["validation"]
        print(
            f"story-plan {args.start}-{args.end}: {manifest['status']} / "
            f"chapters={len(manifest['chapters'])} / "
            f"errors={validation['error_count']} / warnings={validation['warning_count']}"
        )
        for issue in validation["errors"][:10]:
            print(f"ERROR {issue}")
        for issue in validation["warnings"][:10]:
            print(f"WARNING {issue}")
    return 0 if manifest["status"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())

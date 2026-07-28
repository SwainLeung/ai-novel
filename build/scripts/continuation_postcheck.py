#!/usr/bin/env python3
"""continuation_postcheck.py - 续写/章节生成后的轻量设定后检。

它只做可解释的提示，不自动修改正文：未知专名、新称谓、草稿实体被正文使用、
hidden 实体被命中时输出证据，供人工审核和 Web UI 展示。
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from world_model_adapter import BUILD_DIR, load_model, _extract_body, _write_json


def _candidates(text: str) -> List[str]:
    values = []
    values.extend(re.findall(r"[「『]([^」』]{2,20})[」』]", text))
    values.extend(re.findall(r"(?:名为|叫做|称作|自称|号称)\s*([\u4e00-\u9fff]{2,12})(?=[，。！？、\s\"'」』]|$)", text))
    return sorted(set(item.strip() for item in values if item.strip()))


def run_postcheck(chapter: int, body: Optional[str] = None, model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    model = model or load_model()
    if body is None:
        path = BUILD_DIR / "content" / "chapters" / f"ch{chapter:03d}.nwd"
        body = _extract_body(path.read_text(encoding="utf-8")) if path.exists() else ""
    known: Dict[str, Dict[str, Any]] = {}
    for item in model.get("entities", []) + model.get("systems", []):
        for term in [item.get("name", "")] + item.get("aliases", []):
            if term:
                known[term] = item

    issues: List[Dict[str, Any]] = []
    for term in _candidates(body):
        item = known.get(term)
        if not item:
            issues.append({
                "level": "WARNING",
                "category": "unknown_term",
                "term": term,
                "message": f"发现未进入 World Model 的候选专名或称谓：{term}",
                "suggestion": "确认后加入实体索引，或标记为普通描写，避免下一章上下文丢失。",
            })
            continue
        if item.get("status") == "draft":
            issues.append({
                "level": "ERROR",
                "category": "draft_entity_used",
                "term": term,
                "item_id": item.get("id"),
                "message": f"正文使用了尚未人工确认的实体：{term}",
                "suggestion": "先确认实体设定，再进入定稿。",
            })
        elif item.get("visibility") == "hidden":
            issues.append({
                "level": "ERROR",
                "category": "hidden_entity_used",
                "term": term,
                "item_id": item.get("id"),
                "message": f"正文命中了 hidden 实体：{term}",
                "suggestion": "确认是否允许该实体进入当前章节。",
            })

    errors = sum(1 for issue in issues if issue["level"] == "ERROR")
    return {
        "schema_version": "v1.0.0",
        "chapter": chapter,
        "passed": errors == 0,
        "error_count": errors,
        "warning_count": len(issues) - errors,
        "issues": issues,
        "candidate_terms": _candidates(body),
        "model_version": model.get("model_version", "unknown"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="章节续写后检")
    parser.add_argument("--chapter", type=int, required=True)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_postcheck(args.chapter)
    if args.output:
        _write_json(args.output, result)
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"ch{args.chapter:03d}: {'PASS' if result['passed'] else 'FAIL'} / errors={result['error_count']} / warnings={result['warning_count']}")


if __name__ == "__main__":
    main()

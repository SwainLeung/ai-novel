#!/usr/bin/env python3
"""准备 v1.1.0 实体论试运行包，不覆盖全书 canonical 粗纲。"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict

from entity_outline_contract import ENTITY_SCHEMA_VERSION, validate_entity_contract
from generate_full_story_outline import generate
from story_variation_engine import validate_variation_distribution


ROOT = Path(os.environ.get("NOVEL_PROJECT_ROOT", str(Path(__file__).resolve().parents[2]))).resolve()
CANON_PLAN = ROOT / "build" / "pages" / "full-book-chapter-plan.json"
DEFAULT_DIR = ROOT / "build" / "output" / "trials" / "entity_v1_301_350"


def read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare(start: int = 301, end: int = 350, compile_end: int = 400,
            output_dir: Path = DEFAULT_DIR) -> Dict[str, Any]:
    if start > end or end > compile_end:
        raise ValueError("试运行范围必须满足 start <= end <= compile_end")
    current = read_json(CANON_PLAN)
    baseline_rows = {
        int(item["chapter"]): item
        for item in current.get("chapters", [])
        if isinstance(item, dict) and start <= int(item.get("chapter", 0)) <= end
    }

    generated = generate()
    rewritten_rows = {
        int(item["chapter"]): item
        for item in generated.get("chapters", [])
        if isinstance(item, dict) and start <= int(item.get("chapter", 0)) <= compile_end
    }
    missing = [chapter for chapter in range(start, compile_end + 1) if chapter not in rewritten_rows]
    if missing:
        raise RuntimeError(f"生成器未覆盖编译范围：{missing[:10]}")

    contract_errors = []
    explicit_count = 0
    relation_or_visibility_count = 0
    for chapter in range(start, compile_end + 1):
        row = rewritten_rows[chapter]
        if row.get("state_delta") == "explicit":
            explicit_count += 1
        if row.get("relation_changes") or row.get("entity_visibility"):
            relation_or_visibility_count += 1
        result = validate_entity_contract(row, explicit=True)
        contract_errors.extend(result["errors"])
    if contract_errors:
        raise RuntimeError(f"新粗纲实体契约失败：{contract_errors[:3]}")
    variation_validation = validate_variation_distribution(
        [rewritten_rows[ch] for ch in range(start, compile_end + 1)]
    )
    if variation_validation["errors"]:
        raise RuntimeError(
            f"variation contract 缺失：{variation_validation['errors'][:3]}"
        )

    diff_rows = []
    for chapter in range(start, end + 1):
        old = baseline_rows.get(chapter, {})
        new = rewritten_rows[chapter]
        diff_rows.append({
            "chapter": chapter,
            "old_title": old.get("title", ""),
            "new_title": new.get("title", ""),
            "title_changed": old.get("title", "") != new.get("title", ""),
            "old_core": old.get("core", ""),
            "new_core": new.get("core", ""),
            "core_changed": old.get("core", "") != new.get("core", ""),
            "new_entity_change_count": len(new.get("entity_changes", [])),
            "new_relation_change_count": len(new.get("relation_changes", [])),
            "new_visibility_count": len(new.get("entity_visibility", [])),
        })

    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "baseline_canonical_301-350.json", {
        "source": str(CANON_PLAN.relative_to(ROOT)).replace("\\", "/"),
        "chapters": [baseline_rows[ch] for ch in sorted(baseline_rows)],
    })
    trial_plan = {
        "schema_version": ENTITY_SCHEMA_VERSION,
        "status": "ready",
        "scope": {"start": start, "end": compile_end, "chapter_count": compile_end - start + 1},
        "trial_range": {"start": start, "end": end},
        "generated_at": generated.get("generated_at"),
        "source": "prepare_entity_trial_301_350.py -> generate_full_story_outline.py",
        "chapters": [rewritten_rows[ch] for ch in range(start, compile_end + 1)],
        "trial_contract": {
            "outline_floor": {
                "explicit_state_delta": end - start + 1,
                "compile_errors": 0,
                "minimum_entity_changes_per_chapter": 1,
                "minimum_event_impacts_per_chapter": 1,
            },
            "outline_expectation": {
                "relation_or_visibility_ratio": 0.90,
                "stable_id_network": True,
            },
            "prose_floor": {
                "hard_blocks": 0,
                "cn_chars": [2000, 5000],
            },
            "prose_expectation": {
                "ai_approved": 42,
                "risk_average_max": 15,
                "naturalness_average_min": 78,
                "quality_average_min": 88,
                "risk_over_25_max": 5,
            },
            "stretch": {
                "ai_approved": 45,
                "risk_average_max": 12,
                "naturalness_average_min": 80,
                "quality_average_min": 90,
                "entity_continuity_min": 0.90,
            },
            "variation_contract": variation_validation,
        },
    }
    write_json(output_dir / "trial_plan_301-400.json", trial_plan)
    write_json(output_dir / "outline_diff_301-350.json", {
        "baseline_count": len(baseline_rows),
        "rewritten_count": end - start + 1,
        "title_changed_count": sum(1 for item in diff_rows if item["title_changed"]),
        "core_changed_count": sum(1 for item in diff_rows if item["core_changed"]),
        "explicit_count_301_400": explicit_count,
        "relation_or_visibility_count_301_400": relation_or_visibility_count,
        "relation_or_visibility_ratio_301_400": relation_or_visibility_count / max(compile_end - start + 1, 1),
        "contract_error_count_301_400": len(contract_errors),
        "variation_status_301_400": variation_validation["status"],
        "variation_warning_count_301_400": len(variation_validation["warnings"]),
        "chapters": diff_rows,
    })
    return {
        "output_dir": str(output_dir),
        "plan": str(output_dir / "trial_plan_301-400.json"),
        "baseline": str(output_dir / "baseline_canonical_301-350.json"),
        "diff": str(output_dir / "outline_diff_301-350.json"),
        "baseline_count": len(baseline_rows),
        "rewritten_count": end - start + 1,
        "explicit_count_301_400": explicit_count,
        "relation_or_visibility_ratio_301_400": relation_or_visibility_count / max(compile_end - start + 1, 1),
        "contract_error_count_301_400": len(contract_errors),
        "variation_validation": variation_validation,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=int, default=301)
    parser.add_argument("--end", type=int, default=350)
    parser.add_argument("--compile-end", type=int, default=400)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args()
    print(json.dumps(prepare(args.start, args.end, args.compile_end, args.output_dir),
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Rebuild and harden the 348-500 entity-state plan without touching 1-347."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from entity_outline_contract import validate_entity_contract
from generate_full_story_outline import generate
from story_variation_engine import repair_variation_distribution, validate_variation_distribution


ROOT = Path(__file__).resolve().parents[2]
CANONICAL = ROOT / "build" / "pages" / "full-book-chapter-plan.json"
OUTPUT_DIR = ROOT / "build" / "output" / "plans"
TRIAL_DIR = ROOT / "build" / "output" / "trials" / "entity_v1_348_500"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    current = read_json(CANONICAL)
    generated = generate()
    generated_rows = {int(row["chapter"]): row for row in generated["chapters"]}
    target_rows = [generated_rows[number] for number in range(347, 501)]
    repair_result = repair_variation_distribution(target_rows, max_consecutive=3)
    repaired_rows = {int(row["chapter"]): row for row in target_rows}

    entity_errors = []
    for number in range(348, 501):
        entity_errors.extend(validate_entity_contract(repaired_rows[number], explicit=True)["errors"])
    if entity_errors:
        raise RuntimeError(f"348-500 entity contract errors: {entity_errors[:5]}")

    distribution = validate_variation_distribution(
        [repaired_rows[number] for number in range(348, 501)], max_consecutive=3
    )
    if distribution["errors"] or distribution["warnings"]:
        raise RuntimeError(
            "高危 variation 连续复用修复后仍未通过："
            + json.dumps(distribution, ensure_ascii=False)[:2000]
        )

    current_rows = {
        int(row["chapter"]): row for row in current.get("chapters", [])
        if isinstance(row, dict) and row.get("chapter") is not None
    }
    merged = []
    for number in range(1, int(current.get("scope", {}).get("end", 2000)) + 1):
        if number in repaired_rows and number >= 348:
            merged.append(repaired_rows[number])
        elif number in current_rows:
            merged.append(current_rows[number])
        elif number in generated_rows:
            merged.append(generated_rows[number])

    current["chapters"] = merged
    current["generated_at"] = datetime.now().isoformat(timespec="seconds")
    current.setdefault("validation", {})["future_plan_rebuild"] = {
        "scope": [348, 500],
        "entity_error_count": len(entity_errors),
        "variation_repair_count": len(repair_result["repairs"]),
        "variation_validation": distribution,
    }
    current["strategy"] = {
        **current.get("strategy", {}),
        "future_scope_rebuilt": [348, 500],
        "high_risk_variation_policy": "any consecutive reuse >3 is directly repaired",
    }
    write_json(CANONICAL, current)

    trial = {
        "schema_version": generated.get("schema_version"),
        "status": "ready",
        "scope": {"start": 348, "end": 500, "chapter_count": 153},
        "generated_at": current["generated_at"],
        "chapters": [repaired_rows[number] for number in range(348, 501)],
        "entity_contract": {"errors": entity_errors, "error_count": len(entity_errors)},
        "variation_repair": repair_result,
        "variation_validation": distribution,
    }
    write_json(OUTPUT_DIR / "future_plan_348-500.json", trial)
    write_json(TRIAL_DIR / "trial_plan_348-500.json", trial)
    write_json(TRIAL_DIR / "variation_repairs_348-500.json", {
        "generated_at": current["generated_at"],
        "repairs": repair_result["repairs"],
        "validation": distribution,
    })
    print(json.dumps({
        "status": "ready",
        "scope": [348, 500],
        "chapters": 153,
        "entity_errors": len(entity_errors),
        "variation_repairs": len(repair_result["repairs"]),
        "variation_status": distribution["status"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

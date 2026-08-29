#!/usr/bin/env python3
"""Generate a deterministic evidence summary for the remaining novel checklist."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from chapter_quality_guard import assess_body
from entity_outline_contract import validate_entity_contract
from nwd_utils import count_cn_chars
from story_variation_engine import validate_variation_distribution


ROOT = Path(__file__).resolve().parents[2]
CHAPTERS = ROOT / "build" / "content" / "chapters"
TRIAL = ROOT / "build" / "output" / "trials" / "entity_v1_348_500"
STATS = ROOT / "build" / "output" / "stats"
EVALUATIONS = ROOT / "build" / "output" / "evaluations"

HIGH_RISK = (
    "ch272b", "ch273a", "ch273b", "ch278", "ch280",
)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^\[Body\]\s*(.*)$", text)
    return match.group(1).strip() if match else ""


def chapter_snapshot(start: int, end: int) -> dict:
    rows = []
    missing = []
    for chapter in range(start, end + 1):
        path = CHAPTERS / f"ch{chapter:03d}.nwd"
        if not path.exists():
            missing.append(chapter)
            continue
        body = read_body(path)
        assessment = assess_body(body)
        gate = assessment.get("anti_ai_gate") or {}
        rows.append({
            "chapter": chapter,
            "word_count": count_cn_chars(body),
            "word_ok": assessment.get("word_ok", False),
            "opening_hook": assessment.get("has_opening_hook", False),
            "gate": gate.get("gate"),
            "risk_score": gate.get("risk_score"),
            "naturalness_score": gate.get("naturalness_score"),
        })
    return {
        "range": [start, end],
        "present_count": len(rows),
        "missing": missing,
        "rows": rows,
        "word_floor_pass": all(row["word_ok"] for row in rows) and not missing,
        "opening_hook_pass": all(row["opening_hook"] for row in rows) and not missing,
    }


def trial_snapshot() -> dict:
    plan = read_json(TRIAL / "trial_plan_348-500.json")
    rows = [row for row in plan.get("chapters", []) if 348 <= int(row.get("chapter", 0)) <= 500]
    errors = []
    for row in rows:
        errors.extend(validate_entity_contract(row, explicit=True).get("errors", []))
    variation = validate_variation_distribution(rows)
    return {
        "scope": [348, 500],
        "chapter_count": len(rows),
        "explicit_state_delta_count": sum(row.get("state_delta") == "explicit" for row in rows),
        "entity_change_floor_pass": all(len(row.get("entity_changes", [])) >= 1 for row in rows),
        "event_impact_floor_pass": all(len(row.get("event_impacts", [])) >= 1 for row in rows),
        "relation_or_visibility_ratio": sum(
            bool(row.get("relation_changes") or row.get("entity_visibility")) for row in rows
        ) / max(len(rows), 1),
        "contract_error_count": len(errors),
        "contract_errors": errors[:10],
        "variation_validation": variation,
    }


def risk_snapshot() -> dict:
    rows = []
    for key in HIGH_RISK:
        path = STATS / f"{key}_quality.json"
        report = read_json(path) if path.exists() else {}
        remediation = report.get("remediation_plan", {})
        gate = report.get("anti_ai_review_gate", {})
        rows.append({
            "chapter_key": key,
            "report_exists": path.exists(),
            "workflow_status": report.get("workflow_status"),
            "risk_score": gate.get("risk_score"),
            "ai_actions_present": bool(remediation.get("ai_actions")),
            "human_escalation_present": bool(remediation.get("human_escalation_reasons")),
            "human_options_count": len(remediation.get("human_options", [])),
            "execution_route_count": len(remediation.get("execution_route", [])),
            "ai_attempts_completed": remediation.get("ai_attempts_completed", 0),
        })
    return {
        "logical_target_count": len(HIGH_RISK),
        "reports_with_upgrade_package": sum(
            row["ai_actions_present"]
            and row["human_escalation_present"]
            and row["human_options_count"] == 3
            and row["execution_route_count"] == 5
            for row in rows
        ),
        "ai_execution_completed_count": sum(row["ai_attempts_completed"] > 0 for row in rows),
        "rows": rows,
    }


def main() -> int:
    result = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "project": str(ROOT),
        "quality_assess_report": str(ROOT / "build" / "output" / "stats" / "quality_report.json"),
        "trial": trial_snapshot(),
        "prose_348_500": chapter_snapshot(348, 500),
        "high_risk": risk_snapshot(),
        "external_model_blockers": [
            "Agnes API failed at ch348 with TLS UNEXPECTED_EOF_WHILE_READING; local deterministic fallback completed the missing range.",
            "DeepSeek probe returned HTTP 401 Unauthorized; no further external retry is required for the completed range.",
        ],
    }
    EVALUATIONS.mkdir(parents=True, exist_ok=True)
    output = EVALUATIONS / "checklist_status_2026-08-12.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

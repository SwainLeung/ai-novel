#!/usr/bin/env python3
"""Candidate AI-output metrics: draft word-count statistics, generation timing
records, synthetic engine benchmark, and dashboard aggregation.

Deterministic and read-only for existing assets.  Generation scripts record
real per-chapter timings from 2026-09-07 onward; older batches have no timing
history and are never estimated as if they had one.

Boundaries: candidate/not_canon assets only; no canon, publication, or
Readiness state is touched.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from project_context import resolve_context

CN_CHARS_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def count_cn_chars(value: str) -> int:
    return len(CN_CHARS_RE.findall(value or ""))


def metrics_path(context: Any) -> Path:
    return context.workspace_dir / f"{context.project_id}__ai-generation-metrics.jsonl"


def _append_record(context: Any, record: dict[str, Any]) -> Path:
    path = metrics_path(context)
    path.parent.mkdir(parents=True, exist_ok=True)
    record["schema_version"] = "ai-generation-metrics-v1"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return path


def record_generation(
    context: Any,
    *,
    batch: str,
    chapter: int,
    source: str,
    body: str,
    elapsed_ms: float,
    note: str = "",
) -> Path:
    """Record one real AI candidate draft generation timing (deterministic render + write)."""
    return _append_record(context, {
        "kind": "generation",
        "recorded_at": _now(),
        "batch": batch,
        "chapter": int(chapter),
        "source": source,
        "cn_chars": count_cn_chars(body),
        "total_chars": len(body),
        "elapsed_ms": round(elapsed_ms, 1),
        "note": note,
    })


def record_benchmark(context: Any, *, label: str, chapters: int, cn_chars: int, elapsed_ms: float, note: str = "") -> Path:
    """Synthetic engine throughput baseline (deterministic templates, dry render)."""
    return _append_record(context, {
        "kind": "benchmark",
        "recorded_at": _now(),
        "label": label,
        "chapters": int(chapters),
        "cn_chars": int(cn_chars),
        "elapsed_ms": round(elapsed_ms, 1),
        "note": note,
    })


def record_snapshot(context: Any, *, label: str, cn_chars: int, ai_chapters: int, note: str = "") -> Path:
    """Word-count baseline of the current candidate surface for future deltas."""
    return _append_record(context, {
        "kind": "snapshot",
        "recorded_at": _now(),
        "label": label,
        "cn_chars": int(cn_chars),
        "ai_chapters": int(ai_chapters),
        "note": note,
    })


def load_records(context: Any) -> list[dict[str, Any]]:
    path = metrics_path(context)
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                records.append(record)
    return records


def _mean(values: list[float]) -> float:
    return round(sum(values) / max(1, len(values)), 1) if values else 0.0


def _stddev(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return round((sum((value - mean) ** 2 for value in values) / (len(values) - 1)) ** 0.5, 1)


def _percentiles(values: list[float], keys: tuple[str, ...] = ("p25", "p50", "p75")) -> dict[str, float]:
    if not values:
        return {key: 0.0 for key in keys}
    ordered = sorted(values)
    result: dict[str, float] = {}
    for key in keys:
        rank = {"p25": 0.25, "p50": 0.5, "p75": 0.75}[key]
        position = rank * (len(ordered) - 1)
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        frac = position - lower
        result[key] = round(ordered[lower] * (1 - frac) + ordered[upper] * frac, 1)
    return result


def _read_draft_body(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.startswith("---\n"):
        return None
    parts = raw.split("---\n", 2)
    if len(parts) != 3:
        return None
    metadata: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            metadata[key.strip()] = value.strip()
    body = parts[2].strip()
    if body.startswith("# "):
        _, _, body = body.partition("\n")
    body = body.strip()
    return {"metadata": metadata, "body": body}


def draft_stats(project_id: str) -> dict[str, Any]:
    """Word-count statistics over the current candidate draft surface."""
    context = resolve_context(project_id)
    rows: list[dict[str, Any]] = []
    for path in sorted((context.drafts_dir / "candidates").glob("chapter-*.md")):
        parsed = _read_draft_body(path)
        if not parsed:
            continue
        metadata, body = parsed["metadata"], parsed["body"]
        try:
            chapter = int(metadata.get("chapter", "0"))
        except ValueError:
            continue
        if not chapter:
            continue
        cn = count_cn_chars(body)
        source = metadata.get("source", "")
        human_edited = bool(metadata.get("last_human_editor"))
        if human_edited:
            group = "human_edited"
        elif metadata.get("source", "").startswith("author-feedback-lead"):
            group = "auto_lead"
        elif chapter <= 100:
            group = "volume_one"
        else:
            group = "volume_two"
        rows.append({
            "chapter": chapter,
            "cn_chars": cn,
            "total_chars": len(body),
            "source": source,
            "human_edited": human_edited,
            "group": group,
        })
    rows.sort(key=lambda row: row["chapter"])
    by_group: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_group.setdefault(row["group"], []).append(row)

    def block(items: list[dict[str, Any]]) -> dict[str, Any]:
        values = [float(item["cn_chars"]) for item in items]
        return {
            "count": len(items),
            "cn_chars_total": int(sum(values)),
            "cn_chars_mean": _mean(values),
            "cn_chars_median": _percentiles(values, ("p50",))["p50"],
            "cn_chars_p25": _percentiles(values, ("p25",))["p25"],
            "cn_chars_p75": _percentiles(values, ("p75",))["p75"],
            "cn_chars_std": _stddev(values),
        }

    return {
        "project_id": project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "total": block(rows),
        "by_group": {key: block(items) for key, items in sorted(by_group.items())},
        "chapters": rows,
        "boundary": "Read-only candidate word-count statistics over the current draft surface.",
    }


def _chars_per_minute(cn_chars: int, elapsed_ms: float) -> float:
    minutes = elapsed_ms / 60000.0
    return round(cn_chars / minutes, 1) if minutes > 0 else 0.0


def dashboard(project_id: str) -> dict[str, Any]:
    context = resolve_context(project_id)
    stats = draft_stats(project_id)
    records = load_records(context)
    generations = [item for item in records if item.get("kind") == "generation"]
    benchmarks = [item for item in records if item.get("kind") == "benchmark"]
    snapshots = [item for item in records if item.get("kind") == "snapshot"]
    generations_by_batch: dict[str, list[dict[str, Any]]] = {}
    for item in generations:
        generations_by_batch.setdefault(str(item.get("batch")), []).append(item)
    batches = []
    for batch, items in sorted(generations_by_batch.items()):
        elapsed = float(sum(item.get("elapsed_ms", 0) for item in items))
        cn = int(sum(item.get("cn_chars", 0) for item in items))
        batches.append({
            "batch": batch,
            "chapters": len(items),
            "chapter_range": [min(item.get("chapter") for item in items), max(item.get("chapter") for item in items)],
            "cn_chars": cn,
            "elapsed_ms": round(elapsed, 1),
            "chars_per_minute": _chars_per_minute(cn, elapsed),
            "first_recorded_at": items[0].get("recorded_at"),
        })
    latest_snapshot = snapshots[-1] if snapshots else None
    delta = None
    if latest_snapshot:
        current_total = int(stats["total"]["cn_chars_total"])
        delta = {
            "snapshot_label": str(latest_snapshot.get("label", "")),
            "snapshot_at": str(latest_snapshot.get("recorded_at", "")),
            "snapshot_cn_chars": int(latest_snapshot.get("cn_chars", 0)),
            "current_cn_chars": current_total,
            "added_cn_chars": current_total - int(latest_snapshot.get("cn_chars", 0)),
        }
    return {
        "project_id": project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "draft_stats": stats,
        "generation_batches": batches,
        "generation_records_count": len(generations),
        "benchmarks": [
            {
                "label": item.get("label", ""),
                "recorded_at": item.get("recorded_at", ""),
                "chapters": item.get("chapters", 0),
                "cn_chars": item.get("cn_chars", 0),
                "elapsed_ms": item.get("elapsed_ms", 0),
                "chars_per_minute": _chars_per_minute(int(item.get("cn_chars", 0)), float(item.get("elapsed_ms", 0))),
                "note": item.get("note", ""),
            }
            for item in benchmarks
        ],
        "latest_snapshot": latest_snapshot,
        "snapshot_delta": delta,
        "boundary": "Candidate output metrics are read-only observations; they never change prose, Readiness, canon, or publication state.",
    }


def run_benchmark(project_id: str, *, note: str = "dry render of deterministic candidate templates on this machine") -> dict[str, Any]:
    """Synthetic throughput baseline: dry-render every AI-generated chapter body
    that already exists on disk (its own outline/variation), without writing."""
    context = resolve_context(project_id)
    from candidate_draft_variation import render_candidate_draft

    total_cn = 0
    total_ms = 0.0
    chapters = 0
    stats = draft_stats(project_id)
    rows = [row for row in stats["chapters"] if not row["human_edited"]]
    for row in rows:
        chapter = row["chapter"]
        outline_document = None
        if chapter <= 100:
            path = context.pages_dir / f"{context.project_id}__volume-1-detailed-outline-candidates.json"
        else:
            path = context.pages_dir / f"{context.project_id}__volume-2-detailed-outline-candidates.json"
        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        item = next((candidate for candidate in payload.get("chapters", []) if isinstance(candidate, dict) and int(candidate.get("chapter", 0)) == chapter), None)
        if not isinstance(item, dict):
            continue
        variation = item.get("variation") if isinstance(item.get("variation"), dict) else None
        if not variation:
            continue
        started = time.perf_counter()
        body = render_candidate_draft(context.project_id, chapter, str(item.get("title", f"第{chapter}章")), variation, "benchmark-dry-run")
        elapsed = (time.perf_counter() - started) * 1000.0
        total_ms += elapsed
        total_cn += count_cn_chars(body)
        chapters += 1
    if chapters:
        path = record_benchmark(
            context,
            label="deterministic-template-dry-render",
            chapters=chapters,
            cn_chars=total_cn,
            elapsed_ms=total_ms,
            note=note,
        )
    return {
        "project_id": project_id,
        "status": "candidate",
        "canon_status": "not_canon",
        "chapters_rendered": chapters,
        "cn_chars_rendered": total_cn,
        "elapsed_ms": round(total_ms, 1),
        "avg_ms_per_chapter": round(total_ms / max(1, chapters), 2),
        "chars_per_minute": _chars_per_minute(total_cn, total_ms),
        "recorded_at": _now(),
        "metrics_path": str(path) if chapters else "",
        "boundary": "Synthetic benchmark over deterministic templates; it is not a historical generation record.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Candidate AI-output metrics and engine benchmark")
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--benchmark", action="store_true", help="dry-render throughput baseline of deterministic templates")
    parser.add_argument("--snapshot", action="store_true", help="record a word-count baseline of the current candidate surface")
    parser.add_argument("--dashboard", action="store_true", help="print the aggregated dashboard payload")
    parser.add_argument("--note", default="")
    args = parser.parse_args()
    context = resolve_context(args.project_id)
    if args.benchmark:
        print(json.dumps(run_benchmark(args.project_id, note=args.note or "dry render of deterministic candidate templates on this machine"), ensure_ascii=False, indent=2))
    if args.snapshot:
        stats = draft_stats(args.project_id)
        path = record_snapshot(
            context,
            label="candidate-surface-baseline",
            cn_chars=int(stats["total"]["cn_chars_total"]),
            ai_chapters=sum(1 for row in stats["chapters"] if not row["human_edited"]),
            note=args.note or "盘面基线：统计当前 drafts/candidates 全部候选草稿的汉字数。",
        )
        print(json.dumps({"snapshot_at": _now(), "cn_chars": stats["total"]["cn_chars_total"], "metrics_path": str(path)}, ensure_ascii=False, indent=2))
    if args.dashboard:
        print(json.dumps(dashboard(args.project_id), ensure_ascii=False, indent=2))
    if not (args.benchmark or args.snapshot or args.dashboard):
        print(json.dumps(dashboard(args.project_id), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

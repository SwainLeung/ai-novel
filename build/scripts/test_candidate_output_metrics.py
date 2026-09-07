#!/usr/bin/env python3
"""Regression checks for candidate AI-output metrics (word counts, timing records,
benchmark, snapshot delta)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import project_context
from candidate_output_metrics import (
    count_cn_chars,
    dashboard,
    draft_stats,
    load_records,
    record_benchmark,
    record_generation,
    record_snapshot,
)
from generate_volume_one_candidate_drafts import update_volume_one_candidate_draft
from human_writing_readiness import _load, _save, confirm_ai_proposal, readiness_path


def _write_draft(context, chapter: int, body: str, source: str = "volume-one-candidate-generator + repetition-guard-v1") -> None:
    directory = context.drafts_dir / "candidates"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"chapter-{chapter:04d}__volume-one-candidate.md").write_text(
        f"---\nproject_id: {context.project_id}\nchapter: {chapter}\nstatus: candidate\ncanon_status: not_canon\nsource: {source}\n---\n\n# 第{chapter}章 候选\n\n{body}\n",
        encoding="utf-8",
    )


def test_word_count_stats_and_records() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        old_root, old_registry = project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE
        project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = root, root / "projects" / "registry.json"
        try:
            context = project_context.register_project("metrics-book", "Metrics Book", title="Metrics Book")
            body_a = "梁飞凡站在魏都的雨里，看着质子府的灯火一盏一盏熄下去。" * 3
            body_b = "福伯把灯芯挑亮，低声问今夜是否还要出府。梁飞凡没有答话。" * 3
            body_c = "巷口的更夫敲过三更，梁飞凡翻过矮墙，落在积水里没有声响。" * 3
            _write_draft(context, 4, body_a)
            _write_draft(context, 5, body_b)
            _write_draft(context, 6, body_c)
            # chapter 6 marked human-edited by the real save path
            data = _load(readiness_path(context))
            data.setdefault("chapters", {}).update({
                "4": {"chapter": 4, "proposal": {"canon_status": "not_canon"}, "writing_detection": {"state": "locked"}},
                "5": {"chapter": 5, "proposal": {"canon_status": "not_canon"}, "writing_detection": {"state": "locked"}},
                "6": {"chapter": 6, "proposal": {"canon_status": "not_canon"}, "writing_detection": {"state": "locked"}},
            })
            _save(readiness_path(context), data)
            update_volume_one_candidate_draft("metrics-book", 6, body_c, "editor-1", "人工改写第6章。")

            stats = draft_stats("metrics-book")
            assert stats["total"]["count"] == 3
            assert stats["total"]["cn_chars_total"] == count_cn_chars(body_a) + count_cn_chars(body_b) + count_cn_chars(body_c)
            assert stats["by_group"]["volume_one"]["count"] == 2
            assert stats["by_group"]["human_edited"]["count"] == 1

            # timing records
            path = record_generation(context, batch="volume-one-candidates", chapter=4, source="s", body=body_a, elapsed_ms=3.5)
            record_generation(context, batch="volume-one-candidates", chapter=5, source="s", body=body_b, elapsed_ms=1.5)
            record_snapshot(context, label="baseline", cn_chars=stats["total"]["cn_chars_total"], ai_chapters=2)
            record_benchmark(context, label="bench", chapters=2, cn_chars=100, elapsed_ms=0.5)

            payload = dashboard("metrics-book")
            assert payload["generation_records_count"] == 2
            assert payload["generation_batches"][0]["batch"] == "volume-one-candidates"
            assert payload["generation_batches"][0]["chapters"] == 2
            assert payload["generation_batches"][0]["cn_chars"] == count_cn_chars(body_a) + count_cn_chars(body_b)
            assert payload["generation_batches"][0]["chars_per_minute"] > 0
            assert payload["benchmarks"][0]["chapters"] == 2
            assert payload["latest_snapshot"]["label"] == "baseline"
            assert payload["snapshot_delta"]["added_cn_chars"] == 0
            records = load_records(context)
            assert len(records) == 4
            assert all(item.get("schema_version") == "ai-generation-metrics-v1" for item in records)
        finally:
            project_context.REPOSITORY_ROOT, project_context.REGISTRY_FILE = old_root, old_registry



if __name__ == "__main__":
    test_word_count_stats_and_records()
    print("candidate_output_metrics=PASS")

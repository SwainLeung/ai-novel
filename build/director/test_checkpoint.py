#!/usr/bin/env python3
"""Regression tests for Director checkpoint provenance."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("AGNES_API_KEY", "test-key")

import director


def test_checkpoint_records_and_validates_provenance() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        old = (director.OUTPUT_DIR, director.CHECKPOINT_FILE, director.PROMPTS_DIR, director.BASE_DIR)
        try:
            director.OUTPUT_DIR = root / "output"
            director.CHECKPOINT_FILE = director.OUTPUT_DIR / "_checkpoint.json"
            director.PROMPTS_DIR = root / "prompts"
            director.PROMPTS_DIR.mkdir(parents=True)
            director.OUTPUT_DIR.mkdir(parents=True)
            (director.PROMPTS_DIR / "01-test.md").write_text("prompt-v1", encoding="utf-8")
            (director.OUTPUT_DIR / "step-1.json").write_text(json.dumps({"ok": True}), encoding="utf-8")
            director.BASE_DIR = root
            director.save_checkpoint(1)
            record = director.load_checkpoint_record()
            assert record["schema_version"] == "director-checkpoint-v2"
            assert record["prompt_sha256"]
            assert director.checkpoint_matches_current(record)[0] is True
            (director.PROMPTS_DIR / "01-test.md").write_text("prompt-v2", encoding="utf-8")
            assert director.checkpoint_matches_current(record)[0] is False
        finally:
            director.OUTPUT_DIR, director.CHECKPOINT_FILE, director.PROMPTS_DIR, director.BASE_DIR = old


if __name__ == "__main__":
    test_checkpoint_records_and_validates_provenance()
    print("director_checkpoint=PASS")

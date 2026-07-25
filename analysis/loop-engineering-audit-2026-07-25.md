# Loop Engineering Audit - 2026-07-25

Scope: root writing pipeline under `build/scripts`. `NovelForge` and `novelWriter` were treated as separate applications/tools and were not modified.

## Pipeline Loops Reviewed

- Draft loop: `workflow_pipeline.py --step1` -> chapter draft -> human review.
- Revision loop: human edit -> `--step3` comparison -> `--step4` AI optimization.
- Release loop: `--step6` finalization -> quality gate -> memory sync.
- Quality loop: `quality_gate_v2.py --chapters` -> per-chapter score JSON.
- Export loop: `export_pipeline.py` -> txt/docx/html/epub output.

## Findings

1. Export chapter range was declared but not implemented.
   - `python build/scripts/export_pipeline.py txt --chapters 21-25` exported all 2000 chapters.
   - This breaks partial release workflows and makes test exports expensive.

2. Chapter ordering used filename/string order in multiple scripts.
   - `ch1000.nwd` was ordered before `ch101.nwd`.
   - This can corrupt reader order, export order, stats, and any feedback loop using previous chapter context.

3. `.nwd` parsing and chapter range parsing were duplicated.
   - Divergent parsing logic existed in export and quality scripts.
   - This increases drift risk as the `.nwd` format evolves.

4. Workflow writes were not atomic.
   - Workflow tracker and chapter rewrites could be left partially written if interrupted.
   - AI optimization overwrote the active chapter without first creating a pre-change snapshot.

5. Step 1 subprocess failure was not checked.
   - A failed `writing_workbench.py` run could still advance the workflow to completed.

## Iterations Completed

- Added `build/scripts/nwd_utils.py`.
  - Numeric chapter sorting.
  - `--chapters` range parsing, including comma-separated ranges.
  - Shared `.nwd` section parsing utilities.
  - Atomic text and JSON writes.

- Updated `export_pipeline.py`.
  - `--chapters` now filters the chapter list.
  - Chapter order is numeric.
  - `--single`, `--output`, `--platform`, and `--stats` now flow through argparse.

- Updated `quality_gate_v2.py`.
  - Uses shared numeric chapter ordering.
  - Uses shared chapter range parser.
  - Reuses shared Chinese character counting.

- Updated `workflow_pipeline.py`.
  - Workflow DB writes are atomic.
  - Chapter overwrite paths use atomic writes.
  - Step 4 creates a `pre_optimized` snapshot before replacing the active chapter.
  - Step 6 creates a `pre_published` snapshot before finalizing.
  - Step 1 now fails the workflow if the child process returns a non-zero exit code.

## Verification

```powershell
python -m py_compile build\scripts\nwd_utils.py build\scripts\workflow_pipeline.py build\scripts\quality_gate_v2.py build\scripts\export_pipeline.py
python build\scripts\quality_gate_v2.py --chapters 21-25
python build\scripts\export_pipeline.py txt --chapters 21-25 --output build\output\exports\txt_range_test
python build\scripts\workflow_pipeline.py --status 21
```

Observed export result: `导出管线 - 5 章`, chapters 21-25 only.

## Next Recommended Loop

- Add a dedicated consistency gate for chapter sequence gaps, duplicate chapter numbers, and empty titles.
- Add a dry-run flag to `workflow_pipeline.py --step4` and `--step6`.
- Move all destructive chapter writes behind a common "write with snapshot" helper.
- Add unit tests for `nwd_utils.py` and CLI range behavior.

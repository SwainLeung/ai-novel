# Interactive construction engine: bounded vertical slice

## Goal

`NOVEL-P0-001` provides a minimal, end-to-end, human-led construction path for a new novel. It creates an isolated workspace, presents one opening decision, records an identified human reviewer's choice, and persists the resulting branch state.

## Boundary

The implementation lives in `build/interactive_engine/`. It is deliberately not a prose generator, publishing tool, or canon writer. Its state is always `canon_status: "not_canon"`; a later governed workflow must explicitly review and promote any material before it can affect a manuscript or canon.

## State contract

`create_workspace(workspace_root, workspace_id, title, opening_prompt)` creates `<workspace_root>/<workspace_id>/interactive-branch-state.json` only when that directory does not already exist. Workspace IDs are limited to lowercase letters, digits, and hyphens, preventing path traversal. Writes use a same-directory temporary file and `os.replace`.

The initial state contains one `opening-direction` decision with two options. `record_decision(workspace, option_id, reviewer_id)` requires a non-empty reviewer identity, accepts exactly one declared option, changes `status` from `awaiting_decision` to `decision_recorded`, and stores the selected branch in history. Repeated decisions and replacement workspaces are rejected rather than overwritten.

## Operator flow

```powershell
python -m build.interactive_engine create D:\novel-workspaces demo-novel --title "Demo Novel" --opening-prompt "A sealed letter arrives at dawn."
python -m build.interactive_engine decide D:\novel-workspaces\demo-novel investigate --reviewer editor-42
python -m build.interactive_engine show D:\novel-workspaces\demo-novel
```

The commands print the complete persisted state so a caller can hand it to a separate review, planning, or drafting stage without hidden transitions.

## Verification

Run `python build/scripts/test_interactive_engine.py`. The focused checks verify workspace isolation, candidate-only status, atomic persistence, human attribution, branch selection, and rejection of overwrites, repeat decisions, unsafe IDs, and unknown options.

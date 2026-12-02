# PILOT-AINOVEL-001 · 候选稿版本归档（采纳补丁）

本目录是 **AI novel 的规则与验收补丁**，用于把 `candidate_version_archive` 纳入分层门禁。

## 状态

- 采纳补丁已合入 `main`（PR #1 / `47b139f`）。
- **GAP-001 已关闭**：`restore_candidate_draft` 现在拒绝 `baseline`，并抛 `PermissionError`；对应测试从 `expectedFailure` 转为硬断言。
- 该修复是唯一一次业务实现变更（`candidate_version_archive.py`），按 RED→GREEN 执行并留有证据。
- 其余测试仍为 retrofit（实现早于测试），见 `evidence/retrofit.json`。

## 运行

```powershell
cd D:\AI novel\build\scripts
python test_candidate_archive_contract.py
python test_candidate_version_archive.py
python test_agent_governance.py
```

期望：8 tests 全绿；既有归档与治理测试仍 PASS。

## TDD 证据

- 已覆盖：GAP-001（baseline 拒绝）、REQ-004（章节一致性）；两条均保留真实 RED→GREEN。
- GAP-002 经 `DECISION-2026-12-02-RETROFIT-EXCEPTION` 接受为历史例外：不伪造 RED，新变更必须真实红绿。

- `evidence/tdd.json`：GAP-001 的真实 RED→GREEN（同一测试哈希，RED 先失败、GREEN 后通过）。
- `evidence/retrofit.json`：其余 6 项测试为 retrofit，只记录 GREEN，不伪造历史。

## 缺口

| ID | 规则 | 现状 | 关闭方式 |
|---|---|---|---|
| GAP-001 | baseline 版本不可恢复 | **已关闭**：`restore_candidate_draft` 校验 `archived_kind` 并抛 `PermissionError` | - |
| GAP-002 | 历史测试的完整红绿 | **已接受为例外**：6 项 retrofit 无法诚实补 RED；新变更必须 TDD（2027-01-31 复核） | `decisions/DECISION-2026-12-02-RETROFIT-EXCEPTION.json` |

（GAP-003 真值/变异门禁已由 `oracle/` 与 `mutants.json` 关闭，7/7 变异体被杀死。）

## 边界

仅 candidate / not_canon；不触碰 canon、正式章节、发布状态与锁定的 Readiness。

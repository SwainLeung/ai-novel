# PILOT-AINOVEL-001 · 候选稿版本归档（采纳补丁）

本目录是 **AI novel 的规则与验收补丁**，用于把 `candidate_version_archive` 纳入分层门禁。原则：

- **不改业务实现**：`build/scripts/candidate_version_archive.py` 未被修改。
- **先补规范与验收**：`spec.json` / `ddd.json` / `features/` 描述“应该怎样”。
- **黑盒契约测试**：`build/scripts/test_candidate_archive_contract.py` 直接调用现有函数，不改内部。
- **诚实记录缺口**：`REQ-002`（baseline 不可恢复）目前未实现，测试标记为 `expectedFailure`，由后续实现变更关闭。

## 运行

```powershell
cd D:\AI novel\build\scripts
python test_candidate_archive_contract.py
```

期望输出：3 pass + 1 expected failure。

## 缺口

| ID | 规则 | 现状 | 关闭方式 |
|---|---|---|---|
| GAP-001 | baseline 版本不可恢复 | `restore_candidate_draft` 未校验 `archived_kind` | 在恢复前拒绝 `kind=baseline`，抛 `PermissionError`，并去掉测试的 `expectedFailure` |
| GAP-002 | 无 TDD 红绿证据 | 本补丁为 retrofit，实现早于测试 | 下一次真实变更按 RED→GREEN 记录证据 |
| GAP-003 | 无真值/变异门禁 | 目标仓库无 `oracle/`、`mutants.json` | 采纳后按 `examples/PILOT-AINOVEL-001-candidate-archive` 迁移 |

## 边界

仅 candidate / not_canon；不触碰 canon、正式章节、发布状态与锁定的 Readiness。

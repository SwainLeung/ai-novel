# 受保护规则 · 候选稿版本归档（AI novel 采纳补丁）

以下规则是 `PILOT-AINOVEL-001` 的业务真值，Agent 可读、可在测试中断言，但不得修改本目录。

1. 归档只发生在候选稿；`candidate_only=true`、`canon_status=not_canon`，不得触碰 canon/正式章节/发布状态。
2. 同一版本的正文哈希不得被静默改写；恢复必须走正常保存链。
3. `baseline` 只用于对比，不得作为恢复目标（GAP-001，待实现）。
4. 恢复必须提供 >=2 字符的 reviewer 与非空 note；正文与当前稿相同则拒绝。
5. `list_candidate_versions` 必须按 `archived_at` 升序返回，`version_id` 唯一。
6. 规则变更必须先改本目录并签核，再改实现；顺序不可倒置。

违反以上任一条，`G-ORACLE-01` 或 `G-MUT-01` 必须失败。

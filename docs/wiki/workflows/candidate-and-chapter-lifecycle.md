# 候选与章节生命周期边界

## Background

创作管线同时存在正文梗候选、谐音命名候选、导入思路要素、名称候选和章节质量债务。它们都需要“可见、可审核、可撤销”，但不能因为关键词命中、随机选中或普通保存动作就直接改变作品 canon 或章节最终状态。

## Decision

候选决策与章节生命周期分开管理：

- `chapter_lifecycle.py` 负责章节的 `draft`、`review`、`needs_human_review`、`local_quality_debt`、`blocked`、`replan_required`、`final` 和 `published`。
- `candidate_lifecycle.py` 负责创意候选的接受、编辑、拒绝、隔离、撤销和替换；只有调用方明确提供审核者、理由和 `promote_to_canon=true` 时，候选才可进入 canon。
- 两类事件都写入项目级 JSONL，并必须携带 `project_id`；候选事件默认标记可逆和禁止自动转正。

## Current Rule

局部质量债务是“可继续但要追踪”的状态，不等同于 `blocked` 或 `needs_human_review`。正文梗抽取只能生成候选，不能直接创建 `meme_usage` 或人物隐性标签。导入线索先形成 clue 和思路要素候选，正文生成不得直接拼接来源原文。

## Failure Modes

- 只写 `review_status=accepted` 不能视为 canon；必须检查 `canon_status` 和显式审核事件。
- 只有候选 ID 没有项目上下文时，不允许写入审计日志。
- 质量债务若被映射为 `blocked`，会错误停止全书链；若被映射为 `final`，会掩盖未解决问题。
- 事件日志可以支持恢复和追查，但尚未替代 workflow、sync、memory、published 和 export 的统一事务，因此不能据此宣称全链路原子提交。

## Related Modules

- `build/scripts/candidate_lifecycle.py`
- `build/scripts/chapter_lifecycle.py`
- `build/scripts/meme_continuity.py`
- `build/scripts/idea_elements.py`
- `build/scripts/workflow_pipeline.py`

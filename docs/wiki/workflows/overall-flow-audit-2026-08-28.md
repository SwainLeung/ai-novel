# 整体 Workflow 审计：盲点与执行弱点

> 审计日期：2026-08-28  
> 范围：原生创作主线、Director 规划线、章节生产、HITL、质量门禁、同步回写、导出和多作品上下文。

## 结论摘要

当前系统已经具备较完整的“规划 → 生成 → 人工编辑 → 质量检查 → 回写 → 导出”骨架，梗库、人物梗连续性、谐音命名、实体状态契约和多作品目录也已有独立实现。但执行层仍存在四个结构性问题：

1. 定稿入口不唯一，部分入口可以直接写入 `final`。
2. 同步、回写和导出不是统一事务，失败可能留下半完成状态。
3. 新增梗/命名能力没有完全绑定到 `ProjectContext`，存在跨作品读取风险。
4. 导入线索抽象和端到端验收仍是 checklist，尚未达到原生主线的可执行成熟度。

## 当前主链

```text
项目注册/审计
  → SOUL / world / characters / Constitution
  → Director 或原生规划
  → compile_story_plan manifest
  → World Model + entity state + timeline + hooks + variation
  → AI 草稿
  → 人工双栏编辑
  → AI 对比/优化
  → 质量门禁 + Anti-AI Gate
  → 人工审批
  → 定稿与回写
  → TXT/DOCX/HTML/EPUB 导出
```

其中 `build/director/director.py` 是独立的 5 步规划器，`build/scripts/workflow_pipeline.py` 是章节级 6 步人机协同骨架，`build/dashboard/dashboard_server.py` 还存在自己的同步、发布和状态接口。三者目前没有完全收敛为同一状态机。

## 风险登记

| 优先级 | 风险 | 处理方向 |
|---|---|---|
| P0 | `writing_workbench.py`、Dashboard 状态接口和 Dashboard 发布接口没有全部复用统一 finalize 服务 | 以一个服务作为唯一 final/published 写入口，其他入口只提交意图 |
| P0 | Dashboard 同步忽略子进程返回码，可能误标 `synced` | 检查 return code、产物哈希和回写结果；失败保持未同步 |
| P0 | 梗/命名模块部分使用导入时固定路径 | 所有数据访问改为显式项目上下文；增加 A/B 项目隔离测试 |
| P1 | final、workflow、quality、sync、published、memory/canon 分散存储 | 建立可审计事件和幂等补偿机制 |
| P1 | `meme_usage` 依赖显式结构化事件 | 正文抽取只做候选预填，必须经过 AI/人工确认 |
| P1 | Director checkpoint 缺少输入与版本证明 | 保存 project ID、source/manifest hash、schema、model/prompt 和产物 hash |
| P1 | 导入线索 → 思路要素尚未形成统一合同 | 先分层存储来源与抽象，所有组合结果走与原生相同的规划/质量门禁 |
| P2 | legacy/canonical/临时产物并存 | 唯一推荐入口、废弃入口提示和定期项目结构审计 |

## 验收原则

- 单元测试通过只证明局部合同，不代表 UI/API/文件/回写/导出全链路通过。
- 质量债务、人工复审、阻断和需要重规划必须是不同状态，不能压缩为一个布尔值。
- 候选梗、谐音名、导入要素和 AI 抽取结果默认不是 canon。
- 所有失败都应保留原稿、输入版本、错误原因和可恢复位置。

关联入口：[`README.md`](../../../README.md)、[`TODO.md`](../../../TODO.md)、[`docs/changelog/global.md`](../../changelog/global.md)。

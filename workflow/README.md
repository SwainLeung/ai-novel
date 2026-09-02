# 当前写作 Workflow Mermaid 源码

本目录保存当前实际工作流的纯文本 Mermaid 源码。每个 `.txt` 文件可单独复制到支持 Mermaid 的查看器中渲染；它们不是自动执行脚本，也不替代 Readiness、人工确认、canon 或发布的事实记录。

| 文件 | 覆盖范围 | 当前边界 |
|---|---|---|
| `01-governance-and-project-routing.txt` | D 盘治理控制平面、项目注册、仓库审计 | 孤立目录和锁定候选哈希漂移必须人工处理。 |
| `02-candidate-writing-loop.txt` | 新书初设、Readiness、候选纲要/草稿、人工改写与 100 章领先补稿 | 全程 `candidate / not_canon`。 |
| `03-formal-writing-and-publication.txt` | 候选到正式工作稿的桥接、质量、定稿与发布 | `NOVEL-P1-006` 尚未完成，候选不得自动进入正式正文。 |
| `04-dashboard-and-desktop-entry.txt` | 桌面入口、Dashboard、编辑面板与审计视图 | Dashboard 读取持久化状态，不在页面加载时生成或转正内容。 |

流程语义变化时，同步更新本目录、`README.md`、`CHECKLIST.md`、`config/governance-checklist.json`、`STATUS.json` 与 `docs/changelog/global.md`。

# World Model 与章节上下文层

> 在不替换现有 JSON / `.nwd` 数据源的前提下，为 AI Novel 增加统一的设定索引、人工状态和章节上下文清单。

## 1. 目标

- 把世界观、角色、势力、剧情线、时间线、伏笔和体系统一为可检索条目；
- 保留每个条目的来源文件，避免新索引变成第二套不可追溯事实；
- 支持 `draft / confirmed / rejected` 和 `active / reference / hidden`；
- 只把已确认且可见的条目放入写作上下文；
- 对章节生成结果做轻量后检，提示未知专名、新称谓和未确认实体。

## 2. 文件与入口

| 能力 | 文件 |
|---|---|
| 适配层 | `build/scripts/world_model_adapter.py` |
| 续写后检 | `build/scripts/continuation_postcheck.py` |
| 归一化索引 | `build/world_model/world_model.json` |
| 章节上下文清单 | `build/workspace/context_manifests/chNNN_context.json` |
| 默认 Dashboard API | `/api/world-model`、`/api/chapter/{ch}/context-manifest`、`/api/chapter/{ch}/postcheck` |
| FastAPI API | 同名路由 |

## 3. 状态规则

### 3.1 内容状态

| 状态 | 含义 | 能否进入写作上下文 |
|---|---|---|
| `draft` | AI 或人工提出但尚未确认 | 否，只能出现在审核/研究区 |
| `confirmed` | 人工确认的事实 | 取决于 visibility |
| `rejected` | 明确废弃的设定 | 否 |

### 3.2 可见性

| 可见性 | 用途 |
|---|---|
| `active` | 当前写作上下文可用 |
| `reference` | 研究和审核可见，不默认注入正文写作 |
| `hidden` | 暂不暴露，命中时触发后检警告 |

当前同步会保留已有状态；更新状态示例：

```powershell
python build\scripts\world_model_adapter.py --set-state character_xxx --status draft
python build\scripts\world_model_adapter.py --set-state faction_xxx --visibility reference
```

## 4. 同步和上下文装配

```powershell
# 从旧数据源生成/刷新统一索引
python build\scripts\world_model_adapter.py --sync

# 为指定章节生成上下文清单
python build\scripts\world_model_adapter.py --manifest 1 --json
```

上下文清单记录：

- 本章命中的实体和体系；
- 实际进入 writer context 的条目；
- 仅供参考的条目；
- 因 draft/rejected/hidden 被排除的命中；
- 来源文件和上下文规模统计。

## 5. 续写后检

```powershell
python build\scripts\continuation_postcheck.py --chapter 1 --json
```

后检默认只提示，不自动修改正文：

- `unknown_term`：引号内或明确命名句中的候选专名未进入索引；
- `draft_entity_used`：正文使用了尚未人工确认的实体；
- `hidden_entity_used`：正文命中了隐藏实体。

它适合作为人工审核证据，不应把普通修辞或一次性描写直接判定为设定错误。

## 6. Web UI 关系

Dashboard 设定页显示 World Model 摘要；章节审核页和后续编辑器可以使用 context manifest 与 postcheck 结果辅助人工确认。World Model 不直接覆盖 `world.json`，人工确认后才应通过适配层更新状态或回写事实源。

# Human-in-the-loop 写作闭环

本项目的人机协同不是“AI 生成 → 人工看一眼 → 通过/退回”的二值审核，而是一个可回放、可修正、可积累的创作闭环。

## 1. 状态边界

- 正文文件仍是章节事实来源；AI 标记、人工反馈、变量和建议写入 `workspace/hitl/`。
- AI 只能提出问题、候选改法和事实变更建议；人工决定是否接受、局部修改、锁定意图后重写，或拆到上下篇。
- 每次人工操作都生成事件记录，后续可以回答“谁改了什么、为什么改、哪些全局变量因此变化”。

## 2. 规划粒度

全书 dashboard 使用固定节奏矩阵：

```text
全书 → 卷 → 每卷10篇 → 每篇20章
```

现有卷纲中的大篇会映射到 10×20 网格，不破坏原有卷末钩子。每个章节槽位记录正文存在性、中文字符数、AI 标记数、人工反馈数、字数状态和待办状态。

单章正文目标为 2000–3000 个中文字符。超长内容不通过继续堆在一章中消化：先判断是否有两个独立因果阶段；若有，则按上集/下集拆分，并分别保留选择、压力、承接和主题兑现。若只是解释或重复细节，则移到上篇收束或下篇启动。

## 3. 写作库维度

`build/dashboard/hitl.py` 内置可扩展写作库，当前覆盖：结构、人物、冲突、伏笔、感官、对白、世界观、节奏。建议不是固定审稿清单，而是带有触发条件、建议理由、操作动作和标签的可组合卡片。

人工反馈可以指定维度和标记 ID；下一次建议会优先围绕未处理标记和当前字数状态生成，并保留常规创作校准建议，避免把写作退化成只修错误。

## 4. API

- `GET /api/hitl/dashboard`：全书 10×20 dashboard。
- `GET/POST /api/hitl/chapters/{chapter}/markers`：读取或保存 AI 标记。
- `GET/POST /api/hitl/chapters/{chapter}/feedback`：记录人工决定和下一步动作。
- `GET /api/hitl/chapters/{chapter}/comparison`：读取最近一次 AI 草稿/人工手稿差异。
- `POST /api/hitl/chapters/{chapter}/compare`：生成并保存字符级差异，输出新增、删除、替换三类片段。
- `GET /api/hitl/chapters/{chapter}/version-content/{version_id}`：读取版本正文供差异编辑器选择。
- `GET /api/hitl/chapters/{chapter}/suggestions`：获取章节专属多维建议。
- `GET/POST /api/hitl/variables`：读取或回写全局变量。
- `GET /api/hitl/library`：查看完整写作库。

Dashboard 的 `🧭 HITL` 页面是这些 API 的薄客户端；编辑器的 `🌓 差异` 标签用于 AI 草稿/人工手稿对照：AI 独有内容显示红色中划线，人工新增显示绿色高亮，替换内容两侧显示橙色标记。编辑器仍用于正文修改，HITL 页面用于判断、规划、反馈和全局回写。

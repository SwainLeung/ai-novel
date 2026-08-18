# AI Novel 整体 Workflow

> 《苟在异界长生久视》AI 辅助网络小说创作系统的分层流程说明、主流程图和维护约定。

| 字段 | 内容 |
|---|---|
| 文档定位 | 项目级 workflow 总览，不替代具体脚本手册 |
| 当前版本 | v1.5.0 |
| 最后更新 | 2026-07-28 |
| 适用范围 | 从项目规划到章节生成、审核、定稿、导出和反馈回写 |
| 事实来源 | `README.md`、`docs/system/architecture.md`、`build/scripts/`、`world-model.md`、`workflow-overview.mmd` |

## 1. 文档目的

本文件回答三个问题：

1. 项目中有哪些不同层面的流程？
2. 哪些环节构成每一章的核心主流程？
3. 新增脚本或改变步骤后，应该更新哪些文档和状态？

整体设计采用“规划先行、章级循环、人机协同、质量门禁、发布回写”的闭环。宏观设定负责约束方向，章节流程负责生产正文，记忆与一致性系统负责承接上下文，质量和导出系统负责把正文变成可交付版本。

## 2. Workflow 分层

### 2.1 项目治理层：定义边界和事实来源

这一层决定项目“写什么、怎么写、哪些内容不能写”。主要资料包括：

- `novel.SOUL.md`：创作灵魂、文风、平台规则和不可违背的写作原则。
- `build/dict/world.json`：世界观、力量体系、地图、势力和基础设定。
- `build/dict/characters.json`：角色资料和角色关系。
- `build/rules/constitution.json`：从世界观和创作规范抽取出的约束层。
- `build/canon/`：已经发生的角色、事件、地点和时间线事实。
- `docs/changelog/global.md`：项目级变更记录。

治理层的输出不是章节正文，而是后续流程可读取的“约束与事实”。任何生成、优化或发布动作都应尽量基于这一层的数据。

### 2.2 宏观规划层：把长篇目标拆成可执行结构

宏观规划层把全书目标拆为卷、篇、阶段、章节和剧情线。典型数据位于：

- `build/pages/volume-outline.json`：卷级规划。
- `build/pages/arc-outline.json`：篇级和章节级规划。
- `build/pages/macro-architecture.json`：全书宏观架构。
- `build/pages/plot-threads.json`：主线、支线和剧情线程。
- `build/pages/chapter-plans/`：逐章计划。

常用工具包括 `generate_macro_architecture.py`、`fill_chapter_plans.py` 和 `director/director.py`。这一层的核心产物是“下一章为什么写、写什么、写完后会影响什么”。

### 2.3 章级设计层：把章节计划转换成执行上下文

章级设计层把章节计划转化为可供写作和审核使用的 Chapter Blueprint / `.nwd` 元数据，包括：

- 章节目标、章节功能和情绪弧线；
- 悬念密度、认知反转等级和伏笔操作；
- 出场角色、场景、时间线和前置事实；
- 本章需要推进、埋设或回收的剧情线。

相关能力由 `nwd_conversion.py`、`integration_bridge.py`、`chapter_context_service.py` 和章节规划模板共同提供。该层的作用是把“抽象大纲”变成“可以直接执行的写作任务单”。

### 2.4 章节生产层：生成初稿并保存可回退版本

章节生产层负责根据章级上下文生成或编辑正文，主要入口包括：

- `writing_workbench.py`：CLI 写作工作台；
- `generate_chapter.py`：单章生成；
- `bulk_generator.py` / `bulk_generator_v2.py`：批量生成；
- `workflow_pipeline.py --step1 <ch>`：进入章节工作流并生成 AI 初稿；
- `build/content/chapters/chNNN.nwd`：当前章节正文。

写入正文时，工作流应保留版本快照，避免优化或定稿操作覆盖唯一版本。章节文件是正文事实来源，`build/output/versions/` 和 `build/workspace/` 保存流程状态与可回退版本。

### 2.5 人机协同层：围绕一章反复比较和优化

这是每章最核心的执行闭环。AI 负责生成、分析和提出修改，人负责审美判断、事实确认和最终批准。当前脚本把它明确为 6 个步骤，其中 Step 2 和 Step 5 是人工环节：

| 步骤 | 执行者 | 作用 | 主要入口 |
|---|---|---|---|
| Step 1 | AI | 生成章节初稿 | `workflow_pipeline.py --step1 <ch>` |
| Step 2 | 人 | 在编辑器中审阅、修改初稿 | Dashboard / 编辑器 |
| Step 3 | AI | 对比原稿与人工修改稿，生成差异报告 | `workflow_pipeline.py --step3 <ch>` |
| Step 4 | AI | 按问题逐项优化：去 AI 味、补钩子、调节奏 | `workflow_pipeline.py --step4 <ch>` |
| Step 5 | 人 | 审批优化稿；不满意则退回 Step 2 | Dashboard / 编辑器 |
| Step 6 | AI + 系统 | 质量门禁、版本锁定、同步和最终定稿 | `workflow_pipeline.py --step6 <ch>` |

这 6 步是章级主流程的骨架。其他检查、记忆、导出和看板能力都围绕它提供输入或输出。

### 2.6 质量与一致性层：决定章节能否进入定稿

质量层不是单一评分，而是多个门禁的组合：

- 基础质量：字数、章节格式、状态字段和文件完整性；
- 网文表现：开头钩子、对话密度、段落长度、节奏和阅读冲动；
- 风格质量：Anti-AI 规则、模板词、段尾升华、解释型心理描写等；
- 设定一致性：Constitution、世界规则和禁用内容；
- 角色与时间线：角色状态、地点、能力、事件因果和故事时间；
- 伏笔一致性：伏笔是否有效、是否按计划推进或回收。

主要入口和组件：

- `quality_gate_v2.py`：章节质量门禁，已接入 DeepSeek API / 本地 `dry_run` 风格检测；
- `deepseek_style_integration.py`：风格与 Anti-AI 检查；
- `anti_ai_review_gate.py`：将风格规则、结构统计和黄金法则合并为一般 / 优秀 / 高级内部评审 Gate；
- `chapter_quality_guard.py`：生成前置守卫与可审计修复，统一处理字数、开头钩子、模板表达和重复段落/句子；
- `repair_chapters.py`：按质量报告批量修复硬阻断项，先备份再写回，并生成修复审计报告；
- `golden_rules.py`：展示而非讲述、冲突驱动、悬念钩子三条黄金法则；
- `consistency_service.py`：设定、角色、剧情逻辑和伏笔四维一致性检查；
- `check_consistency.py`：一致性检查入口；
- `build/output/stats/`：章节质量报告。

质量层的结论应分为“通过、带警告通过、需要返工、阻断定稿”四类，不应只看一个总分。

### 写作准入与升级闭环（2026-08-11）

质量维度必须在生成前进入提示词，生成后再由同一份门禁执行验收。统一准入合同包含：剧情变化、人物选择与代价、前 500 字具体钩子、人类质感/句式节奏、2000–3000 中文字符交付完整性；超过上限时优先按上下篇拆分冗余细节。

门禁不再把 `needs_human_review` 当成解决方案。每份报告都输出 `ai_actions`、`human_escalation_reasons`、A/B/C `human_options` 和 `execution_route`：系统预检 → AI 按 P0/P1 修复 → 同门禁复评 → 人工选择边界 → AI 执行并复评。

人工只在 AI 达到尝试上限仍未达标、继续整章重写可能损失人物声音/事实，或问题涉及创作意图、视角、章节边界时升级。人工必须选择局部定向修改、锁定意图锚点后 AI 重写、拆解重排/拆章之一，不能只点击“通过”。

### 2.7 记忆与同步层：让下一章知道上一章发生过什么

记忆与同步层负责把正文变化回写到项目事实中：

- 长期记忆：世界观、力量体系、稳定角色设定和永久规则；
- 中期记忆：当前篇的活跃角色、剧情线、时间线和伏笔；
- 短期记忆：当前章的场景状态、临时目标和对话上下文；
- `update_from_chapter.py`：从章节提取信息并同步到设定、角色、事件和伏笔数据；
- `memory_manager.py`：初始化、加载、释放和压缩记忆；
- `NovelDB` / Dashboard：聚合章节、状态、审核和进度数据。

同步的原则是“正文先定稿，事实后回写；回写失败不能伪装成同步成功”。

### 2.8 导出与交付层：把定稿转换为平台产物

只有完成定稿和质量门禁的章节，才应进入导出流程。主要入口是 `export_pipeline.py`，支持：

- TXT：平台投稿和批量阅读；
- DOCX：人工校对和编辑交付；
- HTML：网页预览和内部审阅；
- EPUB：电子书打包；
- 统计报告：章节数、字数、状态和导出摘要。

导出时应使用数字章节排序，并通过 `--chapters` 明确范围，避免把局部验证误导成全书导出。导出产物位于 `build/output/exports/`，不应反向覆盖正文源文件。

## 3. 核心主流程

下面的流程是项目当前最重要的“从规划到交付”主链路。菱形节点表示门禁或人工决策；失败时优先回到最近的可修复环节，而不是直接覆盖定稿。

```mermaid
flowchart TD
    A[项目设定与治理\nSOUL / world / characters / constitution] --> B[宏观规划\n卷 / 篇 / 阶段 / 剧情线]
    B --> C[章节计划与 Blueprint\n目标 / 场景 / 角色 / 伏笔 / 时间线]
    C --> D[World Model 上下文装配\n实体索引 + 记忆 + 当前章状态]
    D --> E[Step 1 AI 生成初稿\n写入 .nwd + 版本快照]
    E --> F{Step 2 人工初审}
    F -->|修改并保存| G[Step 3 AI 对比\n原稿 vs 人工稿]
    F -->|方向不符| E
    G --> H[Step 4 AI 逐项优化\n风格 / 钩子 / 节奏 / 一致性]
    H --> I{Step 5 人工审批优化稿}
    I -->|退回修改| F
    I -->|批准进入定稿| J[Step 6 形成定稿候选]
    J --> K[质量门禁\n字数 / 格式 / 网文表现 / 黄金法则]
    K --> L{质量通过?}
    L -->|否| H
    L -->|是| M[Anti-AI Review Gate\n一般 / 优秀 / 高级]
    M -->|BLOCKED| H
    M -->|通过内部 Gate| N[Web UI 审核面板\n证据 / 风险 / 自然度 / 下一步动作]
    N --> O{人工确认发布?}
    O -->|否，继续修改| H
    O -->|是| P[一致性与事实检查\nConstitution / 角色 / 时间线 / 伏笔]
    P --> Q{一致性通过?}
    Q -->|否| H
    Q -->|是| R[锁定版本并同步事实\ncanon / memory / workflow / dashboard]
    R --> S[导出交付产物\nTXT / DOCX / HTML / EPUB]
    S --> T[发布或内部验收]
    T --> U[反馈回写\n质量报告 / 人工意见 / 读者反馈 / 下一章计划]
    U --> C
```

> 主流程 Mermaid 源文件：`docs/system/workflow-overview.mmd`。修改主流程时先改源文件，再同步本节嵌入图。

### 3.1 主流程的输入输出

| 阶段 | 主要输入 | 主要输出 |
|---|---|---|
| 设定与治理 | SOUL、世界观、角色、规则 | 可执行约束和事实基线 |
| 宏观规划 | 全书目标、篇章结构、剧情线 | 卷纲、篇纲、章节计划 |
| 章级设计 | 章节计划、记忆、伏笔和时间线 | Chapter Blueprint / `.nwd` 元数据 |
| 章节生产 | Blueprint、上下文和模型/人工输入 | 初稿、修改稿、优化稿 |
| 质量门禁 | 章节正文和规则集 | 质量报告、问题清单、通过/返工结论 |
| 定稿同步 | 已审批正文 | final `.nwd`、版本快照、事实回写 |
| 导出交付 | final 正文、平台参数、章节范围 | TXT/DOCX/HTML/EPUB 和统计摘要 |
| 反馈回写 | 质量结果、人工意见、读者反馈 | 下一轮计划和规则调整 |

## 4. 章级主流程的详细子流程

### 4.1 上下文装配流程

写作前先装配上下文，避免模型只看到当前章而忽略长期设定：

```mermaid
flowchart LR
    A[章节计划] --> E[上下文包]
    B[世界观与 Constitution] --> E
    C[角色当前状态] --> E
    D[时间线与伏笔账本] --> E
    E --> F[写作约束]
    E --> G[场景任务]
    E --> H[连续性提醒]
    F --> I[AI 生成或人工写作]
    G --> I
    H --> I
```

### 4.2 人机协同审稿流程

人机协同不是简单的“AI 写完、人看一眼”，而是把人工判断放在两个关键位置：初稿方向确认和优化稿最终批准。

```mermaid
sequenceDiagram
    participant AI as AI 管线
    participant Human as 人工编辑
    participant File as 章节文件/版本库
    participant Report as 对比与质量报告

    AI->>File: 生成 Step 1 初稿并保存快照
    Human->>File: Step 2 审阅、修改、保存人工稿
    AI->>File: Step 3 读取两个版本
    AI->>Report: 输出差异、问题和修改建议
    AI->>File: Step 4 写入优化稿并保留原版本
    Human->>Report: Step 5 审批或提出退回意见
    alt 审批通过
        Human->>AI: 允许进入 Step 6
        AI->>Report: 执行质量与一致性门禁
        AI->>File: 锁定 final 版本
    else 审批不通过
        Human->>AI: 退回人工初审或优化环节
    end
```

### 4.3 质量与一致性门禁流程

质量门禁解决“读起来是否合格”，一致性门禁解决“放进整部小说是否成立”。两者都通过，章节才进入锁定和同步。

```mermaid
flowchart TD
    A[优化稿] --> B[基础检查\n字数 / 格式 / 状态]
    B --> C[网文表现检查\n开头钩子 / 对话 / 段落 / 节奏]
    C --> D[风格检查\nAnti-AI / 模板词 / 解释型表达]
    D --> E[黄金法则检查\n展示 / 冲突 / 悬念]
    E --> F[设定一致性\nConstitution / 禁用内容]
    F --> G[角色与时间线\n状态 / 因果 / 地点 / 能力]
    G --> H[伏笔检查\n铺垫 / 推进 / 回收]
    H --> I{门禁结论}
    I -->|阻断| J[返回优化或人工复审]
    I -->|警告| K[记录警告并由人工确认]
    I -->|通过| L[允许 Step 6 定稿]
```

## 5. 支撑流程

### 5.1 Dashboard 观察与控制流程

Dashboard 是状态观察和人工操作界面，不应成为唯一事实来源。它从 NovelDB、章节文件、质量报告和工作流状态聚合数据，提供：

- 卷 → 篇 → 章三级导航；
- 章节状态、字数、质量分和未同步提示；
- 正文编辑和人工审批；
- 世界观、角色、伏笔和审核面板；
- 当前工作流步骤和历史记录。

```mermaid
flowchart LR
    A[章节文件] --> D[NovelDB 聚合]
    B[workflow 状态] --> D
    C[质量报告 / canon / memory] --> D
    D --> E[Dashboard 展示]
    E --> F[人工编辑]
    E --> G[人工审批]
    F --> A
    G --> H[工作流状态更新]
    H --> B
```

### 5.2 记忆回写流程

章节定稿后，系统需要把正文里的新事实写回角色、时间线、剧情线和伏笔。回写失败时应保留失败状态，不能只更新 Dashboard 上的显示。

```mermaid
flowchart TD
    A[final 章节] --> B[提取新事实]
    B --> C[角色状态]
    B --> D[时间线事件]
    B --> E[剧情线进度]
    B --> F[伏笔状态]
    C --> G[一致性档案 / canon]
    D --> G
    E --> G
    F --> G
    G --> H[中期/长期记忆]
    H --> I[下一章上下文装配]
```

### 5.3 导出与发布流程

导出是交付动作，不是编辑动作。导出前必须明确章节范围、目标平台和当前版本；导出后生成统计摘要，便于核对数量和字数。

```mermaid
flowchart LR
    A[已锁定 final 章节] --> B[选择章节范围]
    B --> C[选择平台参数]
    C --> D[export_pipeline.py]
    D --> E[TXT]
    D --> F[DOCX]
    D --> G[HTML]
    D --> H[EPUB]
    D --> I[导出统计]
    E --> J[内部校对/平台提交]
    F --> J
    G --> J
    H --> J
    I --> K[归档与反馈]
```

## 6. 当前能力状态

| 能力 | 当前状态 | 说明 |
|---|---|---|
| 6 步人机协同章节流程 | 已实现 | `workflow_pipeline.py` 提供 Step 1/3/4/6，Step 2/5 由人工界面承接 |
| 数字章节排序与范围导出 | 已实现 | `nwd_utils.py`、`export_pipeline.py` |
| 章节质量门禁 | 已实现 | `quality_gate_v2.py`，含本地风格检测和可选 DeepSeek |
| Anti-AI 内部评审 Gate | 已实现 | `anti_ai_review_gate.py`，输出一般 / 优秀 / 高级及阻断/复审决策 |
| 章节质量守卫 | 已实现 | `chapter_quality_guard.py` 已接入生成、优化、定稿前置检查；`repair_chapters.py` 支持现有章节定向修复 |
| AI-Nova 风格桥接 | 已实现 | `skills/novel-writing-pipeline/ai_nova_integration/` |
| Constitution 规则层 | 已实现 | `build/rules/constitution.json` 和迁移工具 |
| 角色/时间线/伏笔一致性检查 | 已实现基础版本 | 当前以规则和启发式检查为主 |
| Dashboard / NovelDB | 已实现 | 用于聚合状态、编辑和审核 |
| World Model 适配层 | 已实现基础版本 | 统一实体/关系/体系、状态和 visibility，不替换旧数据源 |
| 章节 context manifest | 已实现基础版本 | 记录实际进入写作上下文的实体和排除项 |
| 续写后检 | 已实现基础版本 | 提示未知专名、未确认实体和 hidden 实体命中 |
| LLM 语义一致性检查 | 规划中 | 见 `docs/future_arboris_integration_plan.json` |
| 质量门禁自动触发重写 | 部分实现 | 已有优化入口，复杂语义返工仍需人工确认 |
| novelWriter 深度 UI 集成 | 规划中 | 见 Arboris 后续整合计划 |

## 7. 运行入口速查

以下命令用于常见操作；命令执行前请确认当前工作目录为 `D:\AI novel`。

```powershell
# 查看某章工作流状态
python build\scripts\workflow_pipeline.py --status 21

# 运行章节工作流
python build\scripts\workflow_pipeline.py --step1 21
python build\scripts\workflow_pipeline.py --step3 21
python build\scripts\workflow_pipeline.py --step4 21
python build\scripts\workflow_pipeline.py --step6 21

# 运行质量门禁
python build\scripts\quality_gate_v2.py --chapters 21-25

# 批量修复硬阻断、字数失败和前30章开头钩子
python build\scripts\repair_chapters.py --chapters 1-300 --first-hooks 30

# 定稿前只读预检
python build\scripts\workflow_pipeline.py --preflight 21

# 导出指定章节
python build\scripts\export_pipeline.py txt --chapters 21-25 --output build\output\exports\txt_range_test

# 启动 Dashboard
cd build\dashboard
python dashboard_server.py
```

## 8. 文档维护约定

当 workflow 发生变化时，按下面顺序更新：

1. 先确认实际脚本入口、输入、输出和失败回退路径；
2. 更新本文件的分层说明、主流程图或能力状态表；
3. 若命令或目录发生变化，同步更新 `README.md`、`docs/system/architecture.md` 或脚本手册；
4. 若涉及功能、管线、正文批处理或协作规则，同步更新 `docs/changelog/global.md`；
5. 运行至少一次相关脚本的语法检查或局部回归，并在变更记录中注明验证命令；
6. 更新时间字段和版本号，避免流程图与实际实现长期漂移；
7. 只要流程语义发生变化，就必须产生版本迭代，不允许只改图、不改版本。

### 8.1 Workflow 版本迭代规则

Workflow 版本采用 `MAJOR.MINOR.PATCH` 三段式版本号。流程变更必须同时更新本文档顶部的“当前版本”、本节更新记录和 `docs/changelog/global.md`。

| 变更类型 | 版本变化 | 判定标准 | 示例 |
|---|---|---|---|
| PATCH | `v1.1.0 → v1.1.1` | 只修正文案、图示、路径说明或补充不改变执行语义的说明 | 修正命令示例、补充字段解释 |
| MINOR | `v1.1.0 → v1.2.0` | 新增流程节点、质量门禁、数据回写或支撑环节，且不破坏原有调用方式 | 增加一个可选审核阶段、接入新的报告输出 |
| MAJOR | `v1.1.0 → v2.0.0` | 调整主流程顺序、删除/重命名必需步骤、改变人工审批边界，或使旧输入/输出不再兼容 | Step 4 改为必经人工环节、修改 `.nwd` 必填字段 |

最低要求如下：

- 改变主流程节点、分支、门禁、状态、输入、输出或责任边界：至少升级 `MINOR`；
- 仅改变描述、示意图布局或无语义的文字：升级 `PATCH`；
- 任何破坏既有调用、数据格式或执行顺序的变更：升级 `MAJOR`；
- 一个提交中包含多种类型时，按最高级别升级；
- 代码已变更但文档版本未同步时，视为 workflow 文档不一致，不得标记为完成。

### 更新记录

| 版本 | 日期 | 说明 |
|---|---|---|
| v1.0 | 2026-07-28 | 建立项目级分层 workflow、章节主流程、质量门禁、记忆回写和导出发布图。 |
| v1.1.0 | 2026-07-28 | 增加 Workflow 版本迭代规则，要求流程语义变更必须同步升级版本。 |
| v1.2.0 | 2026-07-28 | 增加 Anti-AI 内部评审 Gate，并接入质量门禁报告。 |
| v1.3.0 | 2026-07-28 | Web UI 显示 Gate 分级，发布前要求人工确认并阻断 Gate 失败版本。 |
| v1.4.0 | 2026-07-28 | 抽出整体系统 Mermaid 源文件，并把 Web UI Gate、人工发布确认和反馈回写纳入主流程。 |
| v1.5.0 | 2026-07-28 | 增加 World Model 适配层、章节上下文清单和续写后检。 |

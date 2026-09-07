---
activation: AI novel / 网络小说 / 番茄小说 / 都市异能 / 马甲流 / 末世谍战 / 写作管线
sub_memory: D:\AI novel\.hermes\novel.MEMORY.md
soul: D:\AI novel\novel.SOUL.md
---

# AI Novel — 网络小说创作管线

**活跃项目：** 《红尘���愿助力我苟到仙帝？！》 (`nd260830`，主角：梁飞凡)
**状态：** 旧书 `legacy-current` 已于 2026-09-02 归档并停止 Dashboard、生成、审核与发布；活跃候选链已接入重复/占位门禁，`nd260830` 第 1–2 卷未人工编辑候选已重建为章节差异化草稿，仍保持 `candidate / not_canon`。
**最新更新：** 2026-09-03

第二轮高风险修复基线为平均风险 12.5、平均自然度 77.7、平均质量分 88.2，`AI_APPROVED 257/308`，`BLOCKED=0`。当前 `348-500` 验收范围包含 153 个逻辑章节：缺章 0、字数失败 0、开头钩子失败 0、实体契约错误 0、variation 高危警告 0；最终验收记录为 308 份 DOCX、损坏 0，风险分高于 25 的分集为 5 个。仍保留人工复审责任，不将 `needs_human_review` 自动改写为定稿。

2026-08-29 的安全回归复核覆盖 19 个已修改 Python 文件的编译，以及 17 项梗库、生命周期、候选隔离、跨项目隔离、项目路径和 HITL 合同测试，均通过。该轮不运行会改写既有正文或导出物的 `integration_test.py`，因此不将其替代为全链路作品验收。

粗纲与正文生成还支持受控随机临场模块：主线因果锁定，入口、压力、误判、社交摩擦、情绪反应、结尾形态和梗转译方式可变；梗素材位于 `build/dict/meme_bank.json`，现按 20 个语义分类和独立戏剧效果轴管理，可区分喜剧、尴尬、强烈对比、情景冲突等用途，并结合结构化触发条件、玄幻/高武/系统题材标签、风险和转译规则筛选。`build/dict/meme_bindings.json` 支持人物绑定梗、设定自带梗、标签相近推荐和相似梗子候选池；`build/dict/phonetic_pun_bank.json` 提供人名、地名、事件名的谐音命名候选；`build/dict/name_registry.json` 统一管理主角、配角、阵营、势力和事件的正式名、代号、别名及注销历史。系统会跟踪角色跨章节的梗消费，把稳定的语义功能沉淀为暂定人物纹理，并从章节/篇/卷/角色四层检查密度、契合度和审核容忍度；候选不会自动进入正文 canon。

---

> 面向番茄小说平台的 AI 辅助网络小说创作系统。

## 已归档旧书资料（仅供历史追溯）

下列内容属于已归档的 `legacy-current`，不可作为启动、生成或审核入口；当前活跃书与质量门禁见后文“新书初设 Dashboard”。

## 小说速览

| 项目 | 内容 |
|------|------|
| **书名** | 这具身份又死了，完成任务的我依旧在基地重生 |
| **主角** | 季爽（代号：蚯蚓）— 冷血独狼 / 一号实验体（真相） |
| **金手指** | 不死身（马甲克隆体：伪装身份死亡，本体回归基地） |
| **题材** | 都市异能 · 末世谍战 · 马甲流 · 苟道 |
| **暗线** | 不死不是天赋，是实验——每次死亡都有数据从大脑被抽走 |
| **总规划** | 2000章 · 10卷 · 每卷10篇 · 每篇20章 |
| **核心反转** | 守墓人三转：基地NPC→谋害者→最终BOSS（主角用马甲骗世界，守墓人用马甲骗主角） |
| **人设红线** | 冷血 · 单身 · 不圣母 · 不CP |

## 核心能力

### 📊 Dashboard 写作工作台
- **URL:** `http://127.0.0.1:8765`
- 以 卷(Volume)→篇(Part)→章(Chapter) 三级结构展示
- HITL 全书矩阵：每卷 10 篇、每篇 20 章，显示字数预算、AI 标记和人工待办
- 进度追踪 / 在线编辑 / 世界观管理 / 伏笔追踪 / 审核面板
- `🌓 差异` 编辑器：AI 草稿与人工手稿并排对照，新增高亮、删除中划线、替换变色
- 差异统计、版本来源、人工反馈和全局变量写回 `build/workspace/hitl/`
- 每章审核：爽点检测 · 钩子检测 · 节奏分析 · 综合评分
- Anti-AI 内部评审 Gate：一般 / 优秀 / 高级分级，支持阻断、人工复审和高级复审出口
- 章节质量守卫：生成后自动检查字数、开头钩子、模板表达和重复段落；Step 6 遇阻断不得定稿
- 生命周期事件：章节状态、质量门禁、人工确认、同步、回写和定稿变化可写入项目级 JSONL 审计日志
- 正文梗候选抽取：从正文证据预填 `meme_usage` 候选，但不自动绑定角色、不自动形成隐性标签或 canon
- 导入线索抽象：`import_clues.py` 将来源片段、规范化线索和思路要素分层保存，支持可撤销的受控组合候选
- 候选审核边界：`candidate_lifecycle.py` 统一接受、编辑、拒绝、隔离、撤销、替换和显式转正；默认保持 `not_canon`

### 🗄️ NovelDB 数据模型
- 统一 JSON 文件的 CRUD 接口（`build/dashboard/noveldb.py`）
- 自动版本管理 / 同步追踪 / 审核引擎

## 大纲体系（2026-08-07 从零构建）

### 十卷骨架

| 卷 | 章节 | 主题 | 卷末钩子 |
|----|------|------|---------|
| 1 | 001-200 | 无名之辈 | 旧徽章背后浮出名字：棋手 |
| 2 | 201-400 | 风声 | 监控拍到守墓人记录数据 |
| 3 | 401-600 | 棋局 | "你按住的，不是我"；悬赏一号实验体 |
| 4 | 601-800 | 断线 | 假死钓鱼钓出"执棋者" |
| 5 | 801-1000 | 猎人与猎物 | "完美体"=守墓人 |
| 6 | 1001-1200 | 深渊 | "你终于要走了。"弃守基地 |
| 7 | 1201-1400 | 兵变 | 牢房空了：守墓人自己走了出来 |
| 8 | 1401-1600 | 猎王 | 数据流反向，燃料断供 |
| 9 | 1601-1800 | 终极伪装 | "你杀了我的第一张脸，现在要杀最后一张？" |
| 10 | 1801-2000 | 独狼之王 | 焚毁数据·真名揭晓·"又回来了" |

### 节奏设计（番茄适配）
- 黄金三章：ch001-003 完成第一次完整"接单→伪装→潜入→破坏→暴露→死亡→苏醒"循环
- 弧段混用：卷1-2 短弧（3-8章/任务）→ 卷3-6 中弧（20-50章）→ 卷7-10 长弧（百章级）
- 节拍：每 10 章一个小循环，每 50 章一个阶段高潮，每 200 章一个卷高潮
- 独狼赏金任务贯穿全书做节奏调节器

### 世界观要点
- **末世背景**：X-30 年"潮汐事件"全球异能觉醒，旧秩序崩溃，大城邦崛起
- **核心矛盾**：首批觉醒者衰老，"不死"成为掌控阶层唯一话题
- **异能等级**：D→C→B→A→S→王座级（全球不超过10人）
- **主角异能**：D级特异系"存在感稀释"（最废→王座级雏形）
- **阵营**：荣光塔（资本）/黎明教会（信仰）/灰烬军团（军阀）/守夜人公会（行会）/棋手组织（暗面·最隐秘）

## 目录结构

```
D:\AI novel\
├── README.md              ← 本文件（项目入口）
├── novel.SOUL.md          ← 创作灵魂（新书完整规范）
├── .hermes\
│   └── novel.MEMORY.md    ← 持久记忆（项目状态快照）
│
├── build\                 ★ 核心工作目录
│   ├── dict\              ← 世界观 + 角色设定（world.json / characters.json）
│   ├── pages\             ← 规划文件（arc-outline / volume-outline / plot-threads / framing / macro-architecture）
│   ├── scripts\           ← 25+ 管线脚本
│   ├── dashboard\         ← Web 工作台（noveldb.py + server + HTML）
│   ├── director\          ← AI 统筹规划
│   ├── rules\             ← 系统规则（constitution / golden_rules / anti_ai_review_gate）
│   ├── services\          ← 一致性服务（character / timeline / chapter_context）
│   ├── templates\         ← 导出模板
│   ├── content\chapters\  ← 正文 .nwd（待生成）
│   └── output\            ← 导出产物 + 质量统计（待生成）
│
├── docs\
│   ├── arcs\arc-{1..10}\  ← 分卷规划文档
│   ├── system\            ← 系统架构文档
│   └── changelog\         ← 变更记录
│
├── skills\novel-writing-pipeline\  ← 创作管线技能
├── NovelForge\            ← 卡片式创作引擎（第三方）
├── novelWriter\           ← 结构化写作工具（第三方）
├── code\                  ← 工具脚本
└── reference\             ← 参考资料
```

## 快速启动

```powershell
# 启动 Dashboard
cd D:\AI novel\build\dashboard
python server.py --project-id nd260830
# 浏览器打开运行时显示的项目端口（当前为 http://127.0.0.1:8772/writing）
```

`legacy-current` 不可再由此命令激活；运行时只接受状态为 `active` 的 project-v2 项目。候选写作工作流见 [`workflow/02-candidate-writing-loop.txt`](workflow/02-candidate-writing-loop.txt)。

### 新书初设 Dashboard（10 卷 × 100 章）

新书 `nd260830`（《红尘凡愿助力我苟到仙帝？！》／主角：梁飞凡）使用与旧书并列、数据隔离的 Dashboard：

| 入口 | 端口 / 路径 | 用途 |
|---|---|---|
| 旧书 `legacy-current` | 已归档，无 Dashboard 入口 | 仅保留 `archive/legacy-current-20260902/` 历史追溯 |
| 新书创建台 | `http://127.0.0.1:8766` | 创建和配置新书项目 |
| `nd260830` Dashboard | `http://127.0.0.1:8772` | `nd260830` 新版独立工作区；桌面快捷方式从运行时元数据读取当前端口 |
| 初设面板 | `http://127.0.0.1:8772/blueprint` | 10 卷 × 每卷 100 章的初步设定与选择 |
| 新书写作中心 | `http://127.0.0.1:8772/writing` | 左侧 100 章候选草稿目录，右侧 Readiness→粗纲→草稿对照与人工编辑 |
| 正式工作台 | `http://127.0.0.1:8772/workbench?chapter=1` | 当前显示“待接通”安全页；候选转正式工作稿尚未实现，避免误入旧书编辑器 |

初设面板先生成 `candidate / not_canon` 的十卷候选卡（共 1000 章），并显示同一候选边界下的世界观与力量体系。必须由具名人工审核者选择一卷；选择完成后，才可以显式生成全书粗纲和伏笔候选，并进入新书专用 `/writing` 写作中心。未选卷时，新书根入口会回到 `/blueprint`，`/writing` 与 `/index.html` 会保持锁定。此过程不会自动写正文、不会自动转正为 canon，也不会读写旧书数据。

第 1 卷现已建立并确认 100 条 Readiness：写作中心会展示候选数、人工确认数和已锁定检测数。经 2026-09-01 同步复核，100/100 条记录均由具名审核者确认并进入 `writing_detection: locked`；对应的 100 条详细候选章纲和 100 份候选草稿仍是 `candidate / not_canon`，不构成 canon 或发布批准。

第 2 卷（101–200 章）已按相同边界建立第二批 100 条 Readiness、100 条详细候选章纲和 100 份候选草稿，并由 `hao` 确认锁定；资产位于 `projects/nd260830/` 的 Readiness、planning 与 `drafts/candidates/` 目录。当前 `/writing` 侧边栏仍展示第 1 卷，尚未切换为多卷浏览。

黄金三章的当前候选为《恶名囚徒》《死敌同席》《一人双面》：梁飞凡以魏都梁国质子与蒙面大侠的双身份制造“江湖死敌”假象。系统信息按事件递进揭露：第 1 章只给出恶名续命与未知第二反馈，第 2 章揭示善意转修为并用鸟纹旧印引出魏无极残卷，第 3 章才完整交代双身份不可同场、探索点、残篇补全、末法倒计时与前三条探索任务。明面恶质子身份只积累恶名值并兑换寿命，暗面蒙面大侠身份只积累善意值并兑换修为；两张身份不可同时现身，但可在同一事件的不同阶段形成因果纠葛。系统只提供正向结算。该设定同样保持 `candidate / not_canon`。

在具名确认后，第 1 卷前 100 章已形成详细粗纲与候选草稿，草稿位于 `projects/nd260830/drafts/candidates/`；它们不会覆盖 `content/chapters/` 的正式正文，也不能直接进入发布流程。

`/writing` 左侧固定展示第 1–100 章候选草稿目录；选择章节后，右侧并排展示 **Readiness → 详细粗纲 → 候选草稿**，可先核对 5W1H、叙述边界、选择代价和人工审阅重点，再按草稿编辑。保存调用 `PUT /api/volume-one/drafts/{chapter}`，要求具名编辑人和修改说明，只改 `drafts/candidates/` 并追加候选编辑审计记录；不会改动 `content/chapters/`、canon 或发布状态。 每次保存前会把编辑前正文自动归档到 `drafts/candidate-versions/`（覆盖前失败即中止保存），页面底部"候选版本历史与对比"面板支持任意版本与当前稿对比，并可具名回滚到某一版本（回滚走同一保存同步链）。 页面底部另有 **AI 产出统计** 面板（`/api/output-metrics`）：按卷一/卷二自动生成稿与人工编辑稿分组显示汉字总数、均值与分布，自 2026-09-07 起记录每次生成的真实耗时与每分钟输出，并跟踪盘面基线增量；历史批量无计时痕迹，不估算。

人工保存改写后（与“确认本章人工改写”走同一条提取链路），系统会在审计记录中留存编辑前正文，从新旧稿差异提取**修订增量信号**（删除/新增字数、改写比、被删片段中的 AI 模板词与内心独白命中），并提取锚点、开场/收束模式、句长与段长分布、对白段占比、外化通道等观察写入同章 **Readiness 候选观察与观察历史**。仅用项目内具名人工改写稿重建可审阅的**作者风格画像 v2**（分卷分段 + 学习方向聚合）。自动补稿的骨架按画像分布选择开场/收束模式、段落配比与句长目标，并在候选纲要中记录所用的画像决策（`style_execution`）。每累计 10 章确认稿，系统检查是否仍有 100 章候选领先量，不足时自动补齐后续的候选 Readiness、候选纲要与候选草稿；补稿不锁定 Readiness、不覆盖人工稿、不进入 `content/chapters/`，且始终为 `candidate / not_canon`。

`nd260830` 同时启用 **改编优先候选合同**，目标格式为动画、竖屏短剧与漫剧：黄金三章直入可见困境、冲突与钩子；叙事以可分镜动作、具体场景、对白和情绪外化为主，长内心独白作为预警；节奏按三章小爽点、十章大转折；角色必须提供标签、反差、标志物和选角方向。十卷初设卡均带人工维护的市场遴选评分轴：格式适配、开篇钩子、镜头可视化、角色传播、节奏、单元拆分、主线延展与制作成本。所有评分仍须人工填写，不能自动进入 canon。

候选与正式编辑层的桥接仍是独立进行中任务：必须通过显式人工确认创建项目隔离的工作稿，并记录候选来源 hash、工作稿版本、差异合并决定和回滚点。在该能力完成前，`/workbench` 不会加载旧书工作台。

运行 `python build\scripts\audit_volume_one_candidate_workflow.py --project-id nd260830` 可审计第 1 卷 100 章的 Readiness、详细粗纲和候选草稿是否齐全、章节/标题是否对应、Readiness 是否具名确认且锁定，以及所有资产是否仍为 `candidate / not_canon`。审计只读，不会写正文或改变候选状态。

## 多作品项目规范

新小说必须先注册独立的 `project_id`，不要把新内容写入旧根目录：

```powershell
python build\scripts\project_manager.py init alpha-novel --name "Alpha" --title "Alpha" --genre "都市悬疑" --theme "身份与代价"
python build\scripts\project_manager.py audit alpha-novel
python build\scripts\write_next_chapters.py --project-id alpha-novel --start 1 --end 3
```

新项目使用 `projects/<project_id>/` 隔离正文、世界观、记忆、质量报告、人工复审 DOCX、版本和导出物；正文与报告采用 `chapter-0001` canonical 命名，并在正文元数据中写入 `project_id`。`legacy-current` 仅兼容旧根目录，`workspace-default` 是无显式项目时的安全空工作区。

项目级梗库、梗绑定、谐音池和命名注册在 project-v2 下使用 `world/<project_id>__*.json`；旧作品才使用 `build/dict/*.json`。脚本必须通过 `project_id` 或 `NOVEL_PROJECT_ROOT` 选择上下文，不能依赖模块导入时的默认路径。

使用 `python build\scripts\project_structure.py audit-all` 检查所有已登记项目。未登记的 `projects/` 子目录会报告为孤立目录，系统不会自动删除或归属它们。完整规则见 [`docs/system/multi-project-architecture.md`](docs/system/multi-project-architecture.md)。

### D 盘 AI Agent Governance 仓库级治理

仓库级治理由 `D:\AI Agent Manager` 作为控制平面：每次非平凡的本地变更先执行 `adapter prepare`，结构化运行轨迹和检查点只写入忽略的 `.agent-manager/`。项目内审计仍由本仓库脚本执行，控制平面不替代模型、人工确认或候选/正式稿边界。

```powershell
python build\scripts\repository_governance_audit.py
```

该命令汇总活跃已登记项目的 Readiness 状态、项目结构与孤立目录，并仅写入忽略的 `build/workspace/repository-governance-audit.json` 和项目级治理事件。`legacy-current` 已归档，不再参与活跃治理结论；`nd260830` 的 200 条锁定候选因规则迁移产生内容哈希漂移，必须由具名人工重新确认，禁止静默重写锁定/确认哈希；`alpha-novel` 与 `beta-novel` 尚未登记，必须人工选择注册或归档，系统不会自动归属或删除。

## 当前交付验收

`348-500` 的最终验收证据位于：

- `build/output/evaluations/final_checklist_validation_2026-08-12.json`
- `build/output/evaluations/checklist_status_2026-08-12.json`
- `build/output/trials/entity_v1_348_500/variation_repairs_348-500.json`

当前已确认：153/153 逻辑章节存在，实体契约错误为 0，字数和开头钩子检查全通过，variation 检查为 `pass`，DOCX 验收 308 份且损坏 0。剩余工作集中在人工复审和高风险分集的后续 AI/人工处理，不等同于自动定稿。

### 2026-08-28 第一轮 P0 执行加固

- 直接设置 `final` 的工作台和 Dashboard API 已拒绝；发布版本必须提供人工确认并通过统一质量门禁。
- Dashboard 两套服务的同步都实际执行 `update_from_chapter.py`，检查返回码后才写入同步标记；保存草稿不再伪装成已同步。
- 一站式发布改为“统一 preflight → 回写/同步 → 导出 → final”，同步或导出失败不会继续推进 final。
- 梗连续性、梗审核、梗关联、命名注册和 variation 资产改为运行时解析项目路径，新增跨项目路径回归测试。
- 仍待完成：把所有状态、回写、发布和导出收敛为真正的统一事务/事件状态机，并补齐完整 UI/API 端到端测试。

### 2026-08-28 第二轮 P1 能力接线

- 新增 `chapter_lifecycle.py`：统一生命周期枚举、`final/published` 转移条件和项目级 JSONL 事件记录。
- Director checkpoint 升级为 `director-checkpoint-v2`，记录项目、提示词、上游输入、当前产物和模型的哈希/版本信息，恢复前拒绝过期输入。
- `meme_continuity.py` 增加正文梗使用候选抽取；候选默认 `review_required`，必须经过 AI/人工确认后才能进入显式 `meme_usage`。
- 新增 `idea_elements.py` 与 `import_clues.py`：导入内容先形成可追溯 clue，再抽象为可组合思路要素；组合结果保持 `candidate/not_canon/reversible`。
- 仍待完成：将导入候选直接接入原生规划 manifest、卷章约束、查重和完整 UI/API 事务链。

## 整体流程与推荐执行顺序（2026-08-28）

系统当前由“原生创作主线”和“导入/接管可选线”组成，两条线最终都应汇入同一套作品上下文、规划合同、卷章约束、实体状态、质量报告和人工确认机制。导入线目前仍是建设中的可选入口，不能把“能读取文件”误认为“已完成导入到正文的闭环”。

当前实际写作流程的 Mermaid 源码已集中在 [`workflow/`](workflow/README.md)：治理与多作品路由、候选写作闭环、正式稿/发布边界、Dashboard/桌面入口各自独立成图。候选到正式工作稿的桥接仍处于 `NOVEL-P1-006`，图中明确标为待接通，不能据此推断候选草稿会自动进入 `content/chapters/`、canon 或发布。

### 原生创作主线

1. 注册并审计 `project_id`：`project_manager.py init` → `project_structure.py audit`。
2. 建立 SOUL、世界观、角色、Constitution、卷/篇/章规划与伏笔账本。
3. 使用 `compile_story_plan.py` 编译规划 manifest；manifest 必须为 `entity_state_graph v2.0.0` 且状态为 `ready`。
4. 使用 `write_next_chapters.py` 或工作台生成草稿；生成前装配 World Model、实体状态、时间线、伏笔、variation 和梗/命名候选上下文。
5. 人工在 Dashboard 或双栏编辑器修改并保存版本。
6. 运行 `workflow_pipeline.py` 的对比、优化和定稿前检查；质量门禁、Anti-AI Gate 和人工审批共同决定是否可定稿。
7. 定稿后回写 memory/canon/伏笔与工作流状态，最后用 `export_pipeline.py --chapters ...` 导出交付物。

### Director 规划线

`build/director/director.py` 当前是独立的 5 步规划生成器：书级框架 → 角色 → 弧线 → 线索 → Memory Bank。它有独立的 `_checkpoint.json`，现在会记录项目身份、来源/上游/产物哈希、schema、模型与提示词来源，并在续跑前校验一致性；但 Director 本体仍需继续 project-v2 化，不能仅凭输出文件存在就视为可写作。

### 当前实际入口的边界

| 入口 | 已验证作用 | 当前边界 |
|---|---|---|
| `build/director/director.py` | 规划阶段生成、带来源校验的 checkpoint 续跑 | 已记录来源和版本证明；仍未完全接入 project-v2 规划 manifest |
| `build/scripts/write_next_chapters.py` | 受规划 manifest 约束的批量正文生产 | 主要面向连续写作；导入候选包尚未形成统一的规划接入口 |
| `build/scripts/workflow_pipeline.py` | AI 初稿后的对比、优化、定稿前置检查 | Step 2/5 依赖人工界面；并非所有 Dashboard 发布动作都经过这条链 |
| `build/dashboard/dashboard_server.py` | 编辑、同步、发布、导出状态展示 | 存在独立发布/状态接口，需与统一定稿状态机收敛 |
| `build/scripts/export_pipeline.py` | TXT/DOCX/HTML/EPUB/统计导出 | 导出前的“必须是最终批准版本”应由统一状态机保证，而不是由调用者自觉保证 |

## 系统盲点与执行弱点

以下结论来自 2026-08-28 的代码、文档和回归测试核对；它们是风险记录，不代表这些问题已经修复。

| 优先级 | 问题 | 影响 | 证据 |
|---|---|---|---|
| P0 | 存在多个定稿/发布入口：工作台可直接设置 `status:final`，Dashboard 状态接口也可直接写入 `final`；Dashboard 一站式发布没有复用 `workflow_pipeline.py` 的完整定稿前置检查 | 未经人工审批或完整一致性检查的正文可能进入发布状态 | [`writing_workbench.py`](build/scripts/writing_workbench.py#L708)、[`dashboard_server.py`](build/dashboard/dashboard_server.py#L704)、[`dashboard_server.py`](build/dashboard/dashboard_server.py#L243) |
| P0 | 同步调用不严格检查子进程返回码，`sync_single_chapter` 在脚本失败后仍可能标记已同步；发布流程随后继续标记 final 和导出 | memory、伏笔、World Model 与正文产生静默漂移，且看板显示为已同步 | [`dashboard_server.py`](build/dashboard/dashboard_server.py#L225)、[`dashboard_server.py`](build/dashboard/dashboard_server.py#L275) |
| P0 | 多作品上下文尚未贯穿梗连续性、梗审核和命名注册：部分模块在导入时固定 `D:\AI novel`，而批量写作模块是在导入这些模块后才解析项目上下文 | 新项目可能读取或写入旧作品的梗库、梗状态或命名注册表 | [`name_registry.py`](build/scripts/name_registry.py#L15)、[`meme_review.py`](build/scripts/meme_review.py#L12)、[`write_next_chapters.py`](build/scripts/write_next_chapters.py#L37) |
| P1 | final 文件、workflow JSON、质量报告、published marker、sync tracker 分散保存，没有单一事务边界 | 部分步骤成功、后续步骤失败时，系统可能出现“看起来已定稿、实际未同步”的半完成状态 | [`workflow_pipeline.py`](build/scripts/workflow_pipeline.py#L344)、[`workflow_pipeline.py`](build/scripts/workflow_pipeline.py#L361) |
| P1 | `meme_usage` 连续性依赖显式结构化事件；正文没有接入自动抽取时，梗消费和人物隐性标签会漏记 | 人物纹理、密度和持续消费审计可能低估真实使用量 | [`meme_continuity.py`](build/scripts/meme_continuity.py#L4)、[`meme_continuity.py`](build/scripts/meme_continuity.py#L64) |
| P1 | 导入 → 线索 → 思路要素 → 组合实验目前主要停留在 TODO/设计层，尚未与原生规划合同形成同等可执行的入口 | 两条线不能证明真正共享同一数据合同，导入成果容易停留在临时文件或人工搬运 | [`TODO.md`](TODO.md#L63)、[`director/README.md`](build/director/README.md#L3) |
| P1 | Director checkpoint 只有“最后完成步”，缺少输入来源、manifest 哈希、项目身份和提示词/模型版本 | 续跑可能复用过期或跨项目的中间产物 | [`director.py`](build/director/director.py#L185) |
| P1 | 当前回归测试以 Python 单元/契约测试为主；HITL 有局部测试，但没有证明原生、导入、跨项目、API 发布失败和导出失败的端到端矩阵 | 单元测试全绿不能代表真实 UI → API → 文件 → 回写 → 导出链全绿 | [`test_hitl.py`](build/scripts/test_hitl.py)、[`integration_test.py`](build/scripts/integration_test.py) |
| P2 | 旧脚本、legacy 文件名、项目版 canonical 文件名和大量生成产物并存 | 容易误读、误导入、误导出，也增加维护者选择错误入口的概率 | [`project_context.py`](build/scripts/project_context.py#L32)、[`project_structure.py`](build/scripts/project_structure.py#L15) |

### 定稿前的安全原则

- 只有统一状态机可以把章节从 `draft/review` 推进到 `final/published`；直接改元数据不能绕过门禁。
- 同步、质量报告、人工审批、发布快照和导出必须按可重试、可审计、失败可恢复的顺序执行；任何关键子步骤失败都不能写入“成功”状态。
- 所有候选梗、谐音名、导入思路要素和 AI 抽取结果默认保持 `candidate/review_required`，不能静默进入 canon。
- “局部质量债务”可以记录并回收，但必须与 `blocked`、`needs_human_review`、`replan_required` 明确区分，不能用一个布尔值代替决策。

## Agent Git 工作流

后续 agent 对本项目做任何文件更改后，必须同步提交并推送到远端仓库：

- 仓库地址：`https://github.com/SwainLeung/ai-novel`
- 工作分支：`main`
- 开始前先执行：`git status --short --branch`，确认当前工作区状态。
- 如需接续远端最新版本，先执行：`git pull --ff-only origin main`。
- 修改完成后更新相关文档；涉及功能、管线、正文批量处理或协作规则时，同步更新 `docs/changelog/global.md`。
- 验证通过后执行：
  - `git add <changed-files>`
  - `git commit -m "<简明变更说明>"`
  - `git push origin main`
- 如果无法推送，必须在最终回复中说明失败原因、当前 commit hash、未推送的分支状态和下一步命令。

## 入口映射

| 资源 | 路径 |
|------|------|
| Skill（复用知识） | `skills/novel-writing-pipeline/SKILL.md` |
| SOUL（创作灵魂） | `novel.SOUL.md` |
| 项目记忆 | `.hermes/novel.MEMORY.md` |
| Dashboard | `build/dashboard/` |
| 新项目配置 | `projects/<project_id>/config/` |
| 新项目世界观/角色 | `projects/<project_id>/world/` |
| 新项目规划 | `projects/<project_id>/planning/` |
| 新项目正文 | `projects/<project_id>/content/chapters/chapter-0001.nwd` |
| 新项目质量报告 | `projects/<project_id>/output/stats/<project_id>/` |
| 新项目人工复审 | `projects/<project_id>/drafts/human-review/<project_id>/` |
| 导入线索候选包 | `projects/<project_id>/workspace/<project_id>__import-candidates.json` |
| 旧项目兼容数据 | `build/`（仅 `legacy-current`） |
| 分卷文档 | `docs/arcs/arc-{1..10}/README.md` |
| 变更记录 | `docs/changelog/global.md` |
| Workflow 总览 | `docs/system/workflow.md` |
| Anti-AI 评审 Gate | `docs/system/anti-ai-review-gate.md` |
| 章节质量守卫 | `build/scripts/chapter_quality_guard.py` |
| 批量修复入口 | `build/scripts/repair_chapters.py` |
| 导入线索入口 | `build/scripts/import_clues.py` |

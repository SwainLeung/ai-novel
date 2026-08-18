---
activation: AI novel / 网络小说 / 番茄小说 / 都市异能 / 马甲流 / 末世谍战 / 写作管线
sub_memory: D:\AI novel\.hermes\novel.MEMORY.md
soul: D:\AI novel\novel.SOUL.md
---

# AI Novel — 网络小说创作管线

**项目：** 《这具身份又死了，完成任务的我依旧在基地重生》  
**状态：** 前 300 个逻辑章节完成质量复评；`348-500` 试运行正文、实体状态契约、variation 和 DOCX 复审包已完成验收
**最新更新：** 2026-08-18

第二轮高风险修复基线为平均风险 12.5、平均自然度 77.7、平均质量分 88.2，`AI_APPROVED 257/308`，`BLOCKED=0`。当前 `348-500` 验收范围包含 153 个逻辑章节：缺章 0、字数失败 0、开头钩子失败 0、实体契约错误 0、variation 高危警告 0；最终验收记录为 308 份 DOCX、损坏 0，风险分高于 25 的分集为 5 个。仍保留人工复审责任，不将 `needs_human_review` 自动改写为定稿。

粗纲与正文生成还支持受控随机临场模块：主线因果锁定，入口、压力、误判、社交摩擦、情绪反应、结尾形态和梗转译方式可变；梗素材位于 `build/dict/meme_bank.json`，按语境、时效和转译规则管理。

---

> 面向番茄小说平台的 AI 辅助网络小说创作系统。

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
python server.py --project-id legacy-current
# 浏览器打开 http://127.0.0.1:8765
```

HITL 相关 API 位于 `/api/hitl/`，详细接口和工作流见 [`docs/system/hitl-writing-loop.md`](docs/system/hitl-writing-loop.md)。新项目启动时将 `legacy-current` 替换为已注册的 `project_id`。

## 多作品项目规范

新小说必须先注册独立的 `project_id`，不要把新内容写入旧根目录：

```powershell
python build\scripts\project_manager.py init alpha-novel --name "Alpha" --title "Alpha" --genre "都市悬疑" --theme "身份与代价"
python build\scripts\project_manager.py audit alpha-novel
python build\scripts\write_next_chapters.py --project-id alpha-novel --start 1 --end 3
```

新项目使用 `projects/<project_id>/` 隔离正文、世界观、记忆、质量报告、人工复审 DOCX、版本和导出物；正文与报告采用 `chapter-0001` canonical 命名，并在正文元数据中写入 `project_id`。`legacy-current` 仅兼容旧根目录，`workspace-default` 是无显式项目时的安全空工作区。

使用 `python build\scripts\project_structure.py audit-all` 检查所有已登记项目。未登记的 `projects/` 子目录会报告为孤立目录，系统不会自动删除或归属它们。完整规则见 [`docs/system/multi-project-architecture.md`](docs/system/multi-project-architecture.md)。

## 当前交付验收

`348-500` 的最终验收证据位于：

- `build/output/evaluations/final_checklist_validation_2026-08-12.json`
- `build/output/evaluations/checklist_status_2026-08-12.json`
- `build/output/trials/entity_v1_348_500/variation_repairs_348-500.json`

当前已确认：153/153 逻辑章节存在，实体契约错误为 0，字数和开头钩子检查全通过，variation 检查为 `pass`，DOCX 验收 308 份且损坏 0。剩余工作集中在人工复审和高风险分集的后续 AI/人工处理，不等同于自动定稿。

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
| 旧项目兼容数据 | `build/`（仅 `legacy-current`） |
| 分卷文档 | `docs/arcs/arc-{1..10}/README.md` |
| 变更记录 | `docs/changelog/global.md` |
| Workflow 总览 | `docs/system/workflow.md` |
| Anti-AI 评审 Gate | `docs/system/anti-ai-review-gate.md` |
| 章节质量守卫 | `build/scripts/chapter_quality_guard.py` |
| 批量修复入口 | `build/scripts/repair_chapters.py` |

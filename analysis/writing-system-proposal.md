# AI Novel 写作系统 — 综合分析与构建方案

> 日期: 2026-06-21
> 调研范围: GitHub 8个开源项目 + 现有工具栈深度分析

---

## 一、GitHub 开源项目全景评估

### 1. NovelClaw (iLearn-Lab) — ⭐⭐⭐⭐⭐ 最值得集成

**核心优势:**
- **Chapter Control & Memory** 架构最完善: sessions → storyboards → manuscript → character/world views → editable memory banks
- 可检查(inspectable)的工作流: 每一步都有中间产物可审查修改
- FastAPI + Vue 全栈, 本地部署 `http://127.0.0.1:8010`
- 支持 Manuscript Surface (手稿表面层), 即 AI 生成后可直接在表面上编辑
- 有中文 README 和在线试用平台

**架构亮点:**
```
Idea → Storyboard (分镜) → Session (写作会话) 
     → Draft (草稿) → Manusurface (手稿面) → Review → Final
```
每个阶段都有 memory bank 可查可改。

**对我们的价值:** 填补 NovelForge 和 novelWriter 之间的"写作执行层"空白。NovelForge 负责 AI 生成, NovelClaw 负责结构化写作流程+记忆管理, novelWriter 负责导出。

### 2. SAGA (Lanerra) — ⭐⭐⭐⭐ 知识图谱方案

**核心优势:**
- **Neo4j 知识图谱**存储 canon (人物/地点/关系/事件)
- LangGraph 编排工作流, 支持 checkpoint/resume
- Bootstrap 模式: 一句话生成项目骨架
- YAML artifacts + file-based, 人类可读可版本控制

**关键架构:**
```
Canon (Neo4j KG) ←→ Chapters (files)
  ↑                        ↑
人物关系/事件一致性    章节草稿/终稿
```

**缺点:** 明确标注 "not production-ready", 需要 Docker + Neo4j + embedding endpoint, 部署重。

**对我们的价值:** 人物一致性追踪方案。如果我们的小说人物超过10个、跨卷出现, KG 是唯一能自动保证一致性的方案。

### 3. Kimi Writer (Doriandarko) — ⭐⭐⭐⭐ 自主写作 Agent

**核心优势:**
- 基于 Kimi-K2-thinking 模型的**完全自主**写作 Agent
- Token 压缩管理 (200K context, 自动压缩)
- Recovery Mode: 中断后可从 context summary 恢复
- 极简单文件架构 (kimi-writer.py), 适合集成

**关键创新:**
- 三个工具: create_project, write_file (create/append/overwrite), compress_context
- 最大300次迭代, 自动 context compression
- 实时流式输出推理过程和写作内容

**对我们的价值:** 可作为 NovelForge 的后端 LLM 执行器, 提供自主写作能力。

### 4. Maliang AI Novel Writer (Deng-m1) — ⭐⭐⭐ 商业级全栈方案

**核心优势:**
- Flutter + Spring Boot, 最成熟的商业级架构
- **四级结构**: 作品 → 卷 → 章节 → 场景 (比我们现有的三级更细)
- 富文本编辑器 (Flutter Quill), 支持上千章节连续滚动
- AI 工具栏集成 (续写/扩写/润色/翻译/角色设定/大纲生成)
- 世界观设定树 + 提示词管理 + 数据分析后台

**对我们的价值:** 提供了"场景级"管理的思路。现有 novelWriter 只到章节级, Maliang 的场景级管理对长篇网文更有价值。

### 5. Bibisco — ⭐⭐⭐ 人物驱动写作

**核心优势:**
- **Character Questionnaire**: 200+ 问题深入挖掘角色人性
- Premise → Fabula → Narrative Strands → Settings 的叙事理论框架
- 支持 PDF/DOCX/TXT 导出
- 纯桌面应用, 零依赖

**对我们的价值:** 人物深度塑造方法论。NovelForge 的角色卡偏表面, Bibisco 的问卷方法能让角色更立体。

### 6. Book Writer Skill (kshanxs) — ⭐⭐⭐⭐ AI-Native 写作工作室

**核心优势:**
- **Book Memory Bank**: 自动维护 context — 人物/情节/世界/进度
- **Character Arc Matrix**: 逐章情感进展追踪
- **Pacing Blueprint**: 全书级结构网格 + 张力曲线
- **Scene Tension Map**: 每章 1-10 节奏分析
- 出版工具包: blurb/synopsis/query letter/logline

**对我们的价值:** 节奏控制和人物弧线追踪是我们当前最缺的功能。这个 skill 的理念可以直接引入我们的 build/ 体系。

### 7. AI-Writer (BlinkDL) — ⭐⭐ 已过时

- 基于 RWKV, 模型数据全部来自网文
- 明确标注"过时", 仅参考
- 原理: 512 字符上下文 + 概率采样逐字生成
- **教训**: 本地微调模型方向可行, 但需要持续训练维护

### 8. Contoso Creative Writer (Azure) — ⭐⭐ 参考价值有限

- Azure OpenAI 多 Agent 协作示例
- 偏向文章/产品评测, 不是小说创作
- 架构参考价值: multi-agent collaboration pattern

---

## 二、现有工具栈分析

### 当前架构 (三层)

```
┌─────────────────────────────────────────────┐
│  NovelForge (AI Brain)                       │
│  - 角色卡/世界设定生成                        │
│  - LLM 编排                                    │
│  - 提示词管理                                  │
├─────────────────────────────────────────────┤
│  build/ (Custom Data Layer)                  │
│  - dict/characters.json (空模板)              │
│  - dict/world.json (空模板)                   │
│  - pages/volume-outline.json (卷纲)           │
│  - templates/chapter.html (导出模板)          │
│  - settings.json (项目配置)                   │
├─────────────────────────────────────────────┤
│  novelWriter (Export Skeleton)               │
│  - .nwx 项目文件 (XML元数据)                  │
│  - .nwd 章节文件 (纯文本)                     │
│  - HTML/DOCX/EPUB 导出                        │
│  - 状态/标记系统 (New→Finished)               │
└─────────────────────────────────────────────┘
```

### 现有问题

1. **NovelForge 未实际使用**: 克隆了但 workflows/prompts 目录为空, 没有实际配置
2. **build/ 数据为空**: 所有 JSON 都是空模板, 没有真实项目数据
3. **缺少中间层**: NovelForge (生成) 和 novelWriter (导出) 之间没有"写作工作台"
4. **没有记忆/一致性机制**: 跨章人物性格/能力/关系无法自动追踪
5. **没有节奏控制**: 每章张力/剧情密度完全靠人工把控
6. **导出单一**: 只有 HTML, 没有 DOCX/EPUB/TXT 直接导出管线

---

## 三、构建方案 — 四层架构

### 目标架构

```
┌──────────────────────────────────────────────────┐
│  Layer 4: AI Generation Engine (NovelForge 增强)  │
│  - 集成 Kimi Writer 自主写作 Agent                 │
│  - NovelForge 角色卡 → 填充真实数据                │
│  - 多模型路由 (GPT/Claude/Kimi/本地)              │
├──────────────────────────────────────────────────┤
│  Layer 3: Writing Workspace (NEW — NovelClaw 理念)│
│  - Session/Storyboard/Draft/Review 工作流          │
│  - Book Memory Bank (来自 book-writer-skill)      │
│  - Character Arc Matrix + Scene Tension Map       │
│  - 可检查(inspectable)的中间产物                   │
├──────────────────────────────────────────────────┤
│  Layer 2: Canon & Consistency (SAGA 理念)         │
│  - 轻量级 KG: 人物/地点/物品/事件 关系图           │
│  - 不使用 Neo4j (太重), 改用 JSON + 查询脚本      │
│  - 自动一致性检查: 人物能力/性格/时间线             │
├──────────────────────────────────────────────────┤
│  Layer 1: Export Pipeline (novelWriter 增强)      │
│  - .nwx 项目文件 + .nwd 章节文件                  │
│  - HTML/DOCX/TXT/EPUB 多格式导出                  │
│  - 番茄小说/起点 专用格式适配                      │
└──────────────────────────────────────────────────┘
```

### 各层具体实现

#### Layer 4: AI Generation Engine

**集成 Kimi Writer 的自主 Agent 模式:**
```
用户输入: "写第3章, 主角在秘境遇到反派A"
  ↓
Kimi Writer Agent (自主规划):
  1. create_project → 读取现有 world.json + characters.json
  2. 回顾前2章 summaries (consistency check)
  3. write_file → 生成第3章草稿 (append 模式)
  4. compress_context → 生成 .context_summary
  ↓
NovelForge 后处理:
  - 字数检查 (2000-4000)
  - 风格统一 (语气/术语一致性)
  - 敏感词过滤 (平台合规)
```

**NovelForge 增强:**
- 补充 workflows/ 和 prompts/ 目录
- 添加 `generate_chapter.py` 脚本: 读取卷纲 + 前章摘要 → 生成新章
- 添加 `style_guide.json`: 定义叙事风格参数

#### Layer 3: Writing Workspace (核心新增)

**基于 NovelClaw 的 inspectable workspace:**

```
build/workspace/
├── sessions/              # 写作会话
│   ├── 2026-06-21_ch03/
│   │   ├── storyboard.md  # 分镜/大纲
│   │   ├── draft.md       # 草稿
│   │   └── review_notes.md # 审阅意见
├── memory_bank.json       # 全书记忆库 (自动维护)
│   ├── characters/        # 人物状态追踪
│   ├── plot_points/       # 关键情节节点
│   ├── world_state/       # 世界状态变化
│   └── timeline/          # 时间线
├── arc_matrix.json        # 人物弧线矩阵
└── tension_map.json       # 张力曲线
```

**memory_bank.json 结构:**
```json
{
  "version": "1.0",
  "last_updated": "2026-06-21",
  "characters": {
    "主角": {
      "current_level": "筑基中期",
      "inventory": ["玄铁剑", "回春丹×3"],
      "relationships": {"反派A": "敌对", "师妹B": "信赖"},
      "known_secrets": ["身世之谜"],
      "last_seen_chapter": 2
    }
  },
  "plot_timeline": [
    {"chapter": 1, "event": "进入秘境", "location": "苍云山"},
    {"chapter": 2, "event": "首次战斗", "location": "幽谷"}
  ],
  "world_changes": [
    {"chapter": 1, "change": "揭示秘境存在"},
    {"chapter": 2, "change": "反派A势力范围扩展"}
  ]
}
```

**Character Arc Matrix:**
```json
{
  "主角": {
    "ch1": {"emotion": "好奇", "confidence": 3, "knowledge": 2},
    "ch2": {"emotion": "紧张", "confidence": 2, "knowledge": 4},
    "ch3": {"emotion": "愤怒", "confidence": 4, "knowledge": 5},
    "target_final": {"emotion": "坚定", "confidence": 10, "knowledge": 10}
  }
}
```

#### Layer 2: Canon & Consistency

**轻量级一致性检查 (不用 Neo4j):**

```python
# build/scripts/check_consistency.py
"""
检查清单:
1. 人物出场: 本章提到的人物, 在前N章是否出现过? 能力/性格是否一致?
2. 时间线: 本章事件时间是否与之前矛盾?
3. 物品: 本章出现的物品是否在 inventory 中?
4. 地点: 本章地点是否在 world map 中? 路线是否合理?
5. 伏笔: 之前埋下的伏笔是否在本章回收?
"""
```

**数据结构:**
```
build/canon/
├── characters/          # 人物档案 (增强版)
│   ├── protagonist.nwd
│   └── antagonist_a.nwd
├── locations/           # 地点档案
│   └── secret_realm.nwd
├── items/               # 物品/功法档案
│   └── xuantian_sword.nwd
└── events/              # 事件时间线
    └── timeline.json
```

#### Layer 1: Export Pipeline

**novelWriter 增强:**

```
build/output/
├── chapters/            # 原始章节 (.nwd)
├── exports/
│   ├── html/            # 网页版 (番茄小说风格)
│   ├── docx/            # Word 版 (投稿用)
│   ├── txt/             # 纯文本版 (手机阅读)
│   └── epub/            # EPUB 版 (电子书平台)
└── stats/               # 数据统计
    ├── word_count.json
    ├── update_schedule.json
    └── quality_report.json
```

**番茄小说/起点专用导出:**
- 番茄: 每章 2000-3000 字, 标题格式 "第X章 XXX", 段首空两格
- 起点: 每章 3000-4000 字, 可含作者的话 (AQ)
- 七猫: 每章 1500-2500 字, 强节奏

---

## 四、实施路线图

### Phase 1: 基础数据填充 (1-2天)
- [ ] 用 NovelForge 生成一个完整项目的 characters.json + world.json
- [ ] 填充 volume-outline.json (至少1卷, 30-50章)
- [ ] 创建 memory_bank.json 基础结构
- [ ] 编写 `populate_data.py` 脚本: AI 辅助填充角色卡/世界设定

### Phase 2: 写作工作流 (3-5天)
- [ ] 实现 `generate_chapter.py`: 读取卷纲+前章+memory_bank → 生成新章
- [ ] 实现 `check_consistency.py`: 跨章一致性检查
- [ ] 创建 sessions/ 目录结构和 storyboard 模板
- [ ] 集成 Kimi Writer 的自主 Agent 模式 (或等效方案)

### Phase 3: 导出管线 (2-3天)
- [ ] 增强 novelWriter 导出: 添加 TXT/DOCX 专用导出器
- [ ] 平台适配: 番茄/起点/七猫 专用模板
- [ ] 实现 `export_pipeline.py`: 一键导出多格式

### Phase 4: 节奏与质量 (3-5天)
- [ ] 实现 Character Arc Matrix 追踪
- [ ] 实现 Scene Tension Map (每章张力评分)
- [ ] 添加 Pacing Blueprint (全书节奏规划)
- [ ] 质量评分: 字数/节奏/一致性/平台合规

### Phase 5: 迭代优化 (持续)
- [ ] 收集读者反馈数据 → 调整写作策略
- [ ] A/B 测试不同开头/高潮写法
- [ ] 建立风格库: 不同类型网文的叙事模板

---

## 五、关键建议

### 1. 优先集成 NovelClaw 的工作流理念
NovelClaw 的 "inspectable workspace" 是最成熟的长篇写作流程设计。不需要完整部署它的系统, 但它的 **Session → Storyboard → Draft → Review → Final** 五阶段工作流值得直接采用。

### 2. 一致性检查比生成更重要
对于长篇网文, AI 最大的问题是**跨章一致性**。SAGA 的 KG 方案太重, 但轻量级的 memory_bank + consistency checker 必须做。这是区分"玩具"和"生产力工具"的关键。

### 3. 平台适配是刚需
番茄小说/起点的算法推荐机制不同, 章节长度/节奏/开头方式都有差异。导出管线必须支持多平台模板, 最好能根据平台特点自动调整写作策略。

### 4. 避免过度工程化
- 不要用 Neo4j (太重), 用 JSON + 查询脚本
- 不要复刻 Maliang 的全栈 (Flutter+SpringBoot), 我们用 Python 管线
- NovelForge 的 Electron 前端可以先不做, 命令行/脚本先行

### 5. 推荐的 LLM 路由策略
```
角色/世界设定生成 → Claude (长上下文, 结构化输出好)
章节草稿生成 → GPT-4o 或 Kimi (速度快, 成本低)
一致性检查 → 本地规则引擎 (不需要 LLM)
润色/扩写 → GPT-4o-mini (便宜够用)
风格统一 → 自定义规则 + 少量 LLM 调用
```

---

## 六、目录结构目标

```
D:\AI novel\
├── README.md                    # 项目说明
├── CODE_OF_CONDUCT.md           # 行为准则
├── novel.SOUL.md                # 项目灵魂文档
│
├── NovelForge\                  # AI 生成引擎
│   ├── workflows/               # 新增: 写作工作流定义
│   ├── prompts/                 # 新增: 提示词库
│   ├── rules/                   # 现有: 集成规则
│   └── backend/                 # 现有: Python 后端
│
├── novelWriter\                 # 导出管线
│   ├── novelwriter/             # 现有: 核心代码
│   └── sample/                  # 现有: 示例项目
│
├── build\                       # 项目数据 + 脚本
│   ├── settings.json            # 现有: 项目配置
│   ├── dict/                    # 现有: 数据模板
│   │   ├── characters.json
│   │   └── world.json
│   ├── pages/                   # 现有: 页面模板
│   │   └── volume-outline.json
│   ├── templates/               # 现有: 导出模板
│   │   └── chapter.html
│   ├── workspace/               # 新增: 写作工作台
│   │   ├── memory_bank.json
│   │   ├── arc_matrix.json
│   │   ├── tension_map.json
│   │   └── sessions/
│   ├── canon/                   # 新增: 一致性档案
│   │   ├── characters/
│   │   ├── locations/
│   │   ├── items/
│   │   └── events/
│   ├── scripts/                 # 新增: 处理脚本
│   │   ├── generate_chapter.py
│   │   ├── check_consistency.py
│   │   ├── export_pipeline.py
│   │   └── populate_data.py
│   ├── content/                 # 运行时数据
│   │   └── chapters/
│   └── output/                  # 导出结果
│       ├── chapters/
│       ├── exports/
│       └── stats/
│
├── reference\                   # 参考资料
│
├── analysis\                    # 本次调研报告
│   └── writing-system-proposal.md  # ← 本文件
│
└── .hermes\
    └── novel.MEMORY.md          # 现有: Hermes 记忆
```

---

## 七、下一步行动

1. **立即执行**: 创建 `build/workspace/` 和 `build/canon/` 目录结构
2. **本周完成**: Phase 1 (基础数据填充) + Phase 2 前半 (写作工作流)
3. **调研补充**: 深入阅读 NovelClaw 的 `SELECT_MODE.md` 和 `WORKSPACE.md` (如果 README 中有链接)
4. **决策点**: 是否克隆 NovelClaw 作为参考实现? 还是只借鉴其理念?

---
# Lazy-load entry point. Top-level memory activates by detecting the project signal.
# Non-active → Sleep.SOUL.md (wake on read).
activation: AI novel / 网络小说 / 番茄小说 / 起点 / 写作管线
sub_memory: D:\AI novel\.hermes\novel.MEMORY.md
soul: D:\AI novel\novel.SOUL.md
---

# AI Novel — 网络小说创作管线

**项目：** 《苟在异界长生久视》（又名 长生纪）  
**状态：** ✅ 正文 2000 章全部生成 | ✅ 前 30 章优化完成 | ✅ 数据体系搭建  
**最新更新：** 2026-07-28

---

> 面向番茄小说、起点中文网等平台的 AI 辅助网络小说创作系统。

## 小说速览

| 项目 | 内容 |
|------|------|
| **书名** | 《苟在异界长生久视》（长生纪） |
| **主角** | 陈默（陈长生）— 历史系研究生穿越 |
| **金手指** | 长生录/岁月沉淀面板（将时间转化为修为） |
| **题材** | 修仙·苟道流·长生流 |
| **总规划** | 2000章 · 4卷 · 20篇 |
| **已完成** | ch001-100 凡间篇规划重构 · ch001-030 优化版 |
| **总字数** | ~405 万汉字 |

## 核心能力

### 📊 Dashboard 写作工作台
- **URL:** `http://127.0.0.1:8765`
- 以 卷(Volume)→篇(Part)→章(Chapter) 三级结构展示
- 进度追踪 / 在线编辑 / 世界观管理 / 伏笔追踪 / 审核面板
- 每章审核：爽点检测 · 钩子检测 · 节奏分析 · 综合评分
- Anti-AI 内部评审 Gate：一般 / 优秀 / 高级分级，支持阻断、人工复审和高级复审出口

### 近期更新（2026-07-27—2026-07-28）
- 完成 Arboris-Novel 特性整合：Constitution 设定约束、一致性检查、角色状态、时间线、伏笔记忆，以及旧 `world.json` / `.nwd` 迁移工具。
- 接入 AI-Nova 风格质量控制：11 条 Anti-AI 规则、DeepSeek API 风格检测、本地 `dry_run` 检查、章节字数检查、偏好管理与“三大黄金法则”验证。
- Web UI 已接入整体人工审核闭环：Anti-AI Gate 分级展示、待审核版保存、人工确认发布和 Gate 阻断。
- 新增 World Model 适配层：统一实体/关系/体系索引、人工确认状态、章节上下文清单和续写后检。
- 整体系统 Workflow 已迭代至 `v1.5.0`，主流程 Mermaid 源文件为 `docs/system/workflow-overview.mmd`。
- 新增集成说明：`docs/chinese_novelist_integration_guide.md`；后续整合计划：`docs/future_arboris_integration_plan.json`。
- 完整变更记录见：`docs/changelog/global.md`。

### 🗄️ NovelDB 数据模型
- 统一 10+ JSON 文件的 CRUD 接口
- 自动版本管理 / 同步追踪 / 审核引擎
- `build/dashboard/noveldb.py` — 448行

### 📝 章节规格
| Tier | 类型 | 字数 |
|------|------|------|
| T1 | 大纲/设定 | 3000-5000 |
| T2 | 主线章节 | 2000-4000 |
| T3 | 日常/过渡 | 1500-2500 |
| T4 | 番外/短篇 | 1000-2000 |

## Loop Engineering 更新（2026-07-25）

- 完成写作管线审查报告：`analysis/loop-engineering-audit-2026-07-25.md`
- 新增共享工具：`build/scripts/nwd_utils.py`，统一 `.nwd` 章节解析、数字排序、章节范围过滤与原子写入。
- 修复导出范围缺陷：`export_pipeline.py txt --chapters 21-25` 现在只导出 ch021-ch025，不再误导出全部 2000 章。
- 优化质量门禁：`quality_gate_v2.py` 复用数字章节排序与 `--chapters` 范围解析。
- 加固工作流：`workflow_pipeline.py` 对工作流数据库与章节文件采用原子写入，并在覆盖优化稿/发布稿前保留快照。
- 已验证：
  - `python -m py_compile build\scripts\nwd_utils.py build\scripts\workflow_pipeline.py build\scripts\quality_gate_v2.py build\scripts\export_pipeline.py`
  - `python build\scripts\quality_gate_v2.py --chapters 21-25`
  - `python build\scripts\export_pipeline.py txt --chapters 21-25 --output build\output\exports\txt_range_test`
  - `python build\scripts\workflow_pipeline.py --status 21`

## 目录结构

```
D:\AI novel\
├── README.md              ← 本文件（项目入口）
├── novel.SOUL.md          ← 创作灵魂（写作规范/平台规则）
├── .hermes\
│   └── novel.MEMORY.md    ← 持久记忆（项目状态快照）
│
├── build\                 ★ 核心工作目录
│   ├── content\chapters\  ← 2000 章正文 (.nwd 格式)
│   ├── pages\             ← 规划文件（卷纲/篇章/细纲）
│   ├── dict\              ← 世界观 + 角色设定
│   ├── output\            ← 导出产物 + 质量统计
│   ├── scripts\           ← 25+ 管线脚本
│   ├── dashboard\         ← Web 工作台（noveldb.py + server + HTML）
│   ├── memory\            ← 三层记忆系统
│   ├── canon\             ← 一致性档案
│   ├── workspace\         ← 运行态数据
│   └── templates\         ← 导出模板
│
├── docs\                  ← 文档
│   ├── arcs\arc-{1..4}\   ← 4 篇 README + 写作笔记
│   ├── system\            ← 系统架构文档
│   └── changelog\         ← 变更记录
│
├── NovelForge\            ← 卡片式创作引擎（第三方）
├── novelWriter\           ← 结构化写作工具（第三方）
├── code\                  ← 工具脚本
└── reference\             ← 参考资料
```

## 快速启动

```powershell
# 启动 Dashboard
cd D:\AI novel\build\dashboard
python dashboard_server.py
# 浏览器打开 http://127.0.0.1:8765
```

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
| 世界观 | `build/dict/world.json` |
| 角色设定 | `build/dict/characters.json` |
| 篇章规划 | `build/pages/arc-outline.json` |
| 质量统计 | `build/output/stats/` |
| 变更记录 | `docs/changelog/global.md` |
| Workflow 总览 | `docs/system/workflow.md` |
| Anti-AI 评审 Gate | `docs/system/anti-ai-review-gate.md` |
| Workflow Mermaid 源文件 | `docs/system/workflow-overview.mmd` |
| World Model | `build/world_model/`、`docs/system/world-model.md` |

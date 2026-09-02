# 系统文档

## 架构总览

当前新作品标准是 `project-v2`：通用脚本位于仓库级 `build/scripts` 和 `build/dashboard`，每部小说的数据、记忆、正文、报告、复审文档和导出物位于 `projects/<project_id>/` 的独立上下文中。所有脚本通过 `project_context.resolve_context()` 解析路径，不得在业务代码中重新拼接另一部作品的路径。

### project-v2 候选写作链完整性

`nd260830` 第 1 卷的候选写作链固定为 **Readiness → 详细粗纲 → 候选草稿 → Dashboard 对照/人工候选编辑**。`/api/volume-one/workflow` 以章节号聚合三类资产；Dashboard 左侧显示 100 章候选草稿，右侧按同一章节展示写作前提、场景设计和草稿。`PUT /api/volume-one/drafts/{chapter}` 仅接受具名编辑人、修改说明与候选正文，写入 `drafts/candidates/` 及项目级 JSONL 审计记录；它拒绝非候选、跨项目、无说明或越界章节，并不能转为正文、canon 或发布版本。`build/scripts/audit_volume_one_candidate_workflow.py --project-id <project_id>` 会检查 1–100 章的缺失、章节/标题错配、Readiness 确认/锁定缺失，以及 `candidate / not_canon` 边界漂移；审计失败时应先修复链路，再进入人工写作。候选转正式工作稿尚未实现，作为 `NOVEL-P1-006` 受控桥接任务跟踪；project-v2 的 `/workbench` 在桥接完成前只显示安全说明页，不得回退到旧书编辑器。

### 新项目命名契约

```text
project_id: [a-z0-9][a-z0-9._-]{1,63}
正文:       chapter-0001.nwd / chapter-0001a.nwd / chapter-0001b.nwd
质量报告:   chapter-0001.quality.json
人工复审:   chapter-0001.human-review.docx
上下文清单: chapter-0001.context.json
版本快照:   chapter-0001__optimized-<timestamp>.nwd
项目文件:   <project_id>__world.json
以下目录树是旧根目录 `legacy-current` 的兼容层；新作品不应继续向这里写入内容。

```text

旧根目录的 `ch001.nwd` 等命名只作为 `legacy-current` 的兼容格式。新项目可以兼容读取旧章节名，但写入必须使用 canonical 名称；正文元数据必须携带 `project_id`。

```
D:\AI novel\
├── build/                  数据层
│   ├── content/chapters/   正文章节 (.nwd)
│   ├── pages/              规划文件（arc-outline / framing）
│   ├── dict/               角色/世界观数据
│   ├── scripts/            管线脚本（10+ 工具）
│   ├── director/           AI统筹管线
│   ├── dashboard/          Web仪表盘
│   ├── canon/              一致性档案
│   ├── memory/             三层记忆系统
│   │   ├── longterm/       长期记忆（SSD）
│   │   ├── midterm/        中期记忆（RAM）
│   │   └── shortterm/      短期记忆（CPU缓存）
│   ├── workspace/          运行态管理（sync tracker / workflow / published）
│   └── output/             输出产物（versions / exports / stats）
├── docs/                   分篇文档
│   ├── arcs/arc-{1..4}/    各篇 README + CHANGELOG + notes
│   └── system/             系统技术文档
├── novel.SOUL.md           创作灵魂
└── README.md               项目入口
```

## 写作流程

```
┌─ Step 1: AI写作 ───────────────────┐
│ workflow_pipeline.py --step1 <ch>  │
│ → 写入 ch{n}.nwd + 版本快照        │
└─────────────┬──────────────────────┘
              ↓ 人工接手
┌─ Step 2: 人审初稿 ─────────────────┐
│ 在浏览器编辑器修改正文              │
│ → 保存新版本                        │
└─────────────┬──────────────────────┘
              ↓ AI接手
┌─ Step 3: AI对比 ───────────────────┐
│ workflow_pipeline.py --step3 <ch>  │
│ → 输出对比报告                     │
└─────────────┬──────────────────────┘
              ↓
┌─ Step 4: AI逐项优化 ───────────────┐
│ workflow_pipeline.py --step4 <ch>  │
│ → 去AI味 + 强化钩子 + 修正节奏     │
└─────────────┬──────────────────────┘
              ↓ 人工接手
┌─ Step 5: 人审批 ───────────────────┐
│ 在浏览器审阅优化版本                │
│ 如不满意可退回 Step 2              │
└─────────────┬──────────────────────┘
              ↓
┌─ Step 6: 最终定稿 ─────────────────┐
│ workflow_pipeline.py --step6 <ch>  │
│ → quality_gate + 版本锁定 + 联动   │
└────────────────────────────────────┘
```

## 记忆系统架构（SSD/RAM/CPU）

| 层级 | 类比 | 内容 | 生命周期 | 大小限制 |
|------|------|------|---------|---------|
| 短期 | CPU缓存 | 当前章对话上下文/场景状态 | 写完释放 | < 1KB |
| 中期 | RAM | 当前篇活跃角色/剧情线/伏笔 | 写完篇归档 | < 50KB |
| 长期 | SSD | 世界观/力量体系/角色原案 | 永久 | < 500KB |

```powershell
# 查看记忆状态
python build\scripts\memory_manager.py --status
# 加载某章上下文
python build\scripts\memory_manager.py --load <ch>
# 写完一章释放短期
python build\scripts\memory_manager.py --flush <ch>
# 压缩已完成篇的记忆
python build\scripts\memory_manager.py --compact
```

## 全部脚本速查

| 脚本 | 用途 | 关键参数 |
|------|------|---------|
| writing_workbench.py | CLI写作工作台 | `--chapter N --ai/review/status` |
| workflow_pipeline.py | 6步人机协同管线 | `--step1/3/4/6 <ch>` |
| memory_manager.py | 三层记忆管理 | `--init/load/flush/compact/status` |
| impulse_engine.py | 阅读冲动检测 | `ch001.nwd / --all` |
| antitrope_engine.py | 反套路诊断 | `--plan / --suggest` |
| quality_gate_v2.py | 质量门禁 | `--chapters M-N / --fix` |
| check_consistency.py | 一致性检查 | `--all / ch001.nwd` |
| update_from_chapter.py | 写入同步 | `--all / ch001.nwd` |
| export_pipeline.py | 多格式导出 | `txt/docx/html/epub/all` |

## Human-led operating rule

AI-generated drafts, comparisons, and optimization output are candidates and advisory evidence. They do not overwrite a human working version or approve publication by themselves. A chapter may enter `final` or `published` only after the quality gates pass and a named human approval is recorded against the exact approved content hash. Use:

```powershell
python build/scripts/workflow_pipeline.py --approve <chapter> <reviewer-id> "approval note"
python build/scripts/workflow_pipeline.py --step6 <chapter>
```

## Human writing readiness before AI assistance

Before any AI draft, comparison, optimization, or AI-backed quality preflight, AI must generate a complete readiness proposal for the chapter. The mandatory fields are 5W1H — `who`, `what`, `when`, `where`, `why`, `how` — plus `pov_voice`, `emotional_shift`, `canon_constraints`, `decision_stakes`, `output_boundary`, and `human_review_target`. A named human then confirms or rejects the exact proposal; AI may not proceed until the confirmation matches the proposal hash. AI may also attach non-blocking advice for style, reader hook, research boundaries, and risk flags.

```powershell
python build/scripts/workflow_pipeline.py --propose-readiness <chapter> <requester-id> "writing intent"
python build/scripts/workflow_pipeline.py --confirm-readiness <chapter> <reviewer-id> "confirmation note"
```

The HITL API exposes `GET /api/hitl/chapters/{chapter}/readiness`, plus `POST /api/hitl/chapters/{chapter}/readiness/propose` and `POST /api/hitl/chapters/{chapter}/readiness/confirm` for this two-step flow.

### Dashboard editor boundary

The Dashboard uses a locally bundled Tiptap adapter (`build/dashboard/editor/src/tiptap_bridge.js`) as the prose-editing surface. The adapter is deliberately plain-text in this first vertical slice: it edits only the `.nwd` `[Body]` section and mirrors changes into the existing chapter save payload, preserving metadata, versions, readiness state, and the human approval contract as the authoritative workflow. Its `/readiness`, `/candidate`, and `/review` commands are navigation aids only; they never generate prose, overwrite a human draft, or bypass a gate.

To rebuild the tracked browser bundle after changing the adapter:

```powershell
cd build/dashboard/editor
npm install
npm run build
```
| director/director.py | AI统筹规划 | `--step N / --dry-run` |
| dashboard_server.py | Web仪表盘 | 双击 start_dashboard.bat |

# 系统文档

## 架构总览

当前新作品标准是 `project-v2`：通用脚本位于仓库级 `build/scripts` 和 `build/dashboard`，每部小说的数据、记忆、正文、报告、复审文档和导出物位于 `projects/<project_id>/` 的独立上下文中。所有脚本通过 `project_context.resolve_context()` 解析路径，不得在业务代码中重新拼接另一部作品的路径。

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
| director/director.py | AI统筹规划 | `--step N / --dry-run` |
| dashboard_server.py | Web仪表盘 | 双击 start_dashboard.bat |

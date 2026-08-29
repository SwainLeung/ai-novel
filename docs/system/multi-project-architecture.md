# 多小说项目架构

本系统采用“一个通用管线 + 多个隔离项目上下文”的结构。

## 1. 项目边界

每部小说都有独立的 `project_id` 和根目录：

```text
projects/<project_id>/
├── config/
│   ├── project.<project_id>.json # 作品身份、类型、主题、风格 profile
│   ├── soul.<project_id>.md      # 作品创作灵魂
│   └── settings.<project_id>.json
├── content/chapters/            # .nwd 正文
├── planning/                    # 粗纲、卷纲、伏笔账本、manifest
├── world/                       # 世界观、人物、World Model
├── memory/                      # 长中短期记忆
├── workspace/                   # 工作流状态、上下文清单
├── output/
│   ├── versions/<project_id>/   # 优化、发布、回滚快照
│   ├── exports/<project_id>/    # TXT/DOCX/HTML/EPUB 等导出物
│   ├── stats/<project_id>/      # 质量报告
│   └── repair/<project_id>/     # 修复产物
└── drafts/human-review/<project_id>/ # 人工复审 DOCX
```

新项目统一使用 `project-v2`。目录之外，文件自身也必须能表达归属：项目级 JSON 使用 `<project_id>__<artifact>.json`；正文使用 `chapter-0001.nwd`、`chapter-0001a.nwd`、`chapter-0001b.nwd`；质量报告使用 `chapter-0001.quality.json`；人工复审使用 `chapter-0001.human-review.docx`；上下文清单使用 `chapter-0001.context.json`。正文元数据必须包含 `project_id:<project_id>`。

版本和比较产物沿用同一章节主键：

```text
chapter-0001__optimized-20260812_120000.nwd
chapter-0001__published-20260812_120000.nwd
chapter-0001__comparison.json
```

这样即使文件从项目目录中单独复制出来，也可以通过路径、文件名和正文元数据三层信息追溯所属作品。

旧根目录注册为 `legacy-current`，只用于显式兼容既有资料；已删除产品名称不属于默认上下文。未选择项目时使用空的 `workspace-default`，不会读取旧正文。

## 2. 通用管线与可变 profile

脚本是共享的，数据不是共享的。所有核心脚本通过 `project_context.resolve_context()` 取得路径，并支持：

```text
--project-id PROJECT_ID
--project-root PATH
NOVEL_PROJECT_ID / NOVEL_PROJECT_ROOT
```

项目 profile 把“作品身份”和“表达方式”注入管线：

```json
{
  "project_id": "example-novel",
  "title": "示例小说",
  "genre": "都市悬疑",
  "theme": "身份、代价与关系",
  "style_profile": {
    "voice": "冷峻、克制、短句",
    "pacing": "前三章高压，章末强钩子",
    "sentence_texture": "长短句交替",
    "dialogue_ratio": "20-35%",
    "taboos": ["不要仙侠词汇"],
    "signature_motifs": ["雨衣", "旧收音机"]
  }
}
```

管线始终区分：

- `canon_lock`：人物状态、时间线、因果链、伏笔边界，不得被风格改写；
- `style_profile`：叙述声音、句法、节奏、对白比例、意象和禁用项，可以随作品变化；
- `output_profile`：平台字数、章节格式、DOCX/HTML/EPUB/TXT 导出方式。

因此，悬疑、科幻、历史、仙侠等主题可以共用规划、写作、质量、修复和导出代码，同时保持各自的内容身份。

## 3. 推荐命令

```powershell
python build\scripts\project_manager.py init alpha-novel --name "Alpha" --title "Alpha Title" --genre "都市悬疑" --theme "身份与代价"
python build\scripts\project_manager.py init beta-novel --name "Beta" --title "Beta Title" --genre "科幻" --theme "记忆与选择"

python build\scripts\generate_full_story_outline.py --project-id alpha-novel
python build\scripts\compile_story_plan.py --project-id alpha-novel --start 1 --end 100 --write
python build\scripts\write_next_chapters.py --project-id alpha-novel --start 1 --end 10
python build\scripts\quality_gate_v2.py --project-id alpha-novel --chapters 1-10
python build\scripts\export_pipeline.py docx --project-id alpha-novel --single
```

同时运行多部小说时，为每个 dashboard 进程指定不同的 `NOVEL_PROJECT_ID`；API `/api/project/current` 会返回当前进程绑定的项目，避免看板串书。

## 4. 隔离规则

禁止跨项目复用：人物、世界观、记忆、章节、质量报告、人工复审 drafts、版本快照和 exports。跨项目参考必须先复制为新项目的显式资料，并由该项目重新确认 canon。

## 5. 注册、审计与孤立目录

```powershell
python build\scripts\project_manager.py list
python build\scripts\project_manager.py show <project_id>
python build\scripts\project_manager.py audit <project_id>
python build\scripts\project_structure.py audit-all
```

`legacy-current` 是旧根目录的显式兼容上下文，不是新作品默认上下文；`workspace-default` 是安全空工作区。`projects/` 下未登记的目录会被审计标记为 `orphan_project_directory`。系统不会自动删除、改名、迁移或注册孤立目录，必须先人工确认其作品归属。

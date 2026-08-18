# 全局变更记录 — 《这具身份又死了，完成任务的我依旧在基地重生》

> 历史记录（下）属于旧项目《苟在异界长生久视》：2026-08-07 已全部清退素材与中间状态（commit 665ad18），仅保留历史文本备查。

## 2026-08-18 — HITL 差异编辑器与全书节奏 Dashboard

### 变更

- 新增 Human-in-the-loop 全书 Dashboard：按每卷 10 篇、每篇 20 章建立可追踪的节奏矩阵，展示正文存在性、2000–3000 中文字符预算、AI 标记和人工待办。
- 新增 AI 草稿/人工手稿差异编辑器：AI 独有内容使用红色中划线，人工新增使用绿色高亮，替换内容使用橙色标记，并提供统一变更流和新增/删除/替换统计。
- 新增版本正文读取与差异保存接口：差异记录包含来源版本、比较编号、片段级变更和统计，并写入 `build/workspace/hitl/` 事件日志。
- 章节保存时自动记录字数预算状态；人工反馈、AI 标记、全局变量和差异记录进入同一 HITL 状态层。
- 核心章节生成/质量守卫口径统一为 2000–3000 中文字符；超长内容优先按上下篇拆分或迁移冗余细节。
- 启动脚本改为显式启动 `server.py --project-id legacy-current`，避免默认进入空工作区。

### 验证

- `build/scripts/test_hitl.py`：5 项通过。
- 项目隔离、manifest、admission contract 回归测试通过。
- FastAPI HITL 接口、版本差异接口和前端 JavaScript 解析测试通过。

## 2026-08-12 — Checklist、348-500 验收与文档状态同步

### 变更

- `348-500` 正文验收完成：153/153 个逻辑章节存在，缺章、字数失败和开头钩子失败均为 0。
- entity-state manifest 与实体契约验收完成：实体契约错误为 0，人物纹理、连续性快照和状态回写证据已纳入最终验收。
- variation 高危规则完成闭环：连续复用超过 3 章直接删除原选择并重选，`348-500` 最终 `warnings=0`。
- 人工复审 DOCX 完成可读性验收：308 份生成，损坏 0；`needs_human_review` 仍表示待人工处理，不等同于自动定稿。
- README 与 TODO checklist 已同步到 2026-08-12 状态；历史 19 个高风险分集与当前验收范围的 5 个高风险分集分开记录，避免混淆。

### 证据

- `build/output/evaluations/final_checklist_validation_2026-08-12.json`
- `build/output/evaluations/checklist_status_2026-08-12.json`
- `build/output/trials/entity_v1_348_500/variation_repairs_348-500.json`

## 2026-08-12 — 多作品文件架构与命名规范

### 变更

- 新项目统一使用 `project-v2`：`projects/<project_id>/` 隔离正文、设定、记忆、工作流、导出物和人工复审文档。
- 新正文统一使用 `chapter-0001.nwd`、`chapter-0001a.nwd`、`chapter-0001b.nwd`；质量报告、人工复审和上下文清单分别使用 `.quality.json`、`.human-review.docx`、`.context.json` 后缀。
- 项目级文件使用 `<project_id>__<artifact>` 前缀，版本与比较文件使用章节主键，文件脱离目录后仍可追溯项目归属。
- `legacy-current` 保留为旧根目录兼容上下文，`workspace-default` 保留为安全空工作区；未登记的 `alpha-novel`、`beta-novel` 目录只做审计提示，不自动删除、迁移或注册。
- 新增项目结构审计与命名回归测试，并让 NovelDB、工作流版本快照兼容 canonical/legacy 两种章节名。

## 2026-08-10 — 前 300 章写作与全链路测试完成

### 变更

- 补齐 `ch214-ch300` 正文，前 300 个逻辑章节现已全部落盘。
- 超长章节支持模型拆分与自然段边界保底拆分，使用 `a/b` 集次保持逻辑章号连续。
- 章节生成支持 `--end` 断点目标、最终短稿恢复、紧急整章生成和模型调用重试；失败时拒绝覆盖已有正文。
- 一致性检查接入新版世界地点表，普通“地/门/楼”等词片段不再被批量误报为地点。
- 质量门禁区分 `needs_human_review` 与 `blocked`，局部人工复审不再伪装成全局硬失败。
- 前 300 个逻辑章节的 TXT、DOCX、HTML、EPUB 导出完成；EPUB 文件名保留上下集后缀，避免重复条目。

### 验证

- 大纲约束评估：300/300 个逻辑章节识别成功，无缺章。
- 质量门禁：前 300 章完成真实运行，平均质量分约 70，人工复审与阻断项已写入报告。
- 跨章一致性：扫描 300 个逻辑章节，WARNING 为 0。
- 导出管线：TXT、DOCX、HTML、EPUB 全部生成成功。

## 2026-08-09 — 第一篇收尾 ch066-100（100/100 章落盘，全 PASS）

### 变更
- `build/content/chapters/ch067.nwd ~ ch100.nwd` 新增 34 章，第一篇「第一张脸」全部完成（ch001-100）
- `docs/arcs/arc-1/part1-ch067-100-plan.md` 新增：ch067-100 细纲（据爆筹备→首次中弧→篇末收束）
- 剧情推进：铁砧帮内部周旋（067-075：驴子内鬼/旧徽章/账房/鬼头帮收编）→ 中弧前奏（076-080：火药单/踩点/圆规/两帮火并/钥匙）→ 据点爆破高潮（081-090：JX活货/临时工/清洁工潜入/布线/温岐山对峙/内斗引爆/交出闷棍，climax ch90）→ 篇末收束（091-100：追查/医馆搬家/蚯蚓代号/对账/死人记号/铁砧遗物/新单/复盘夜/守字来信/荣光塔档案室钩子）
- `drafts/ch001.docx ~ ch100.docx` 100 章单章 Word 文档已生成（每次改稿后重导）
- 伏笔推进：旧徽章（ch62→70/71/95/96 拓片0874）、门缝眼睛（→70/85-86 温岐山→99 守字来信）、圆规找死而复生者（57→77/82）、JX 编号活货（72/81/83/84）、蚯蚓代号公开（93/100）、记忆编辑（91/94/98）
- 人设红线保持：不圣母（ch84 实验体不救）、借刀必成（ch87 借鬼头帮的刀）、冷血收束（ch79/90 马甲假死脱身）

### 验证
- `python build/scripts/quality_gate_v2.py --chapters 67-100` → 34 章全 PASS，平均 80 分，全部 Gate:优秀
- 已修复的典型问题：字数不足（目标 Body≥2500 不扣分）、开头 500 字钩子、对话占比 15-60%、tell 词（想起/知道/注意到/感觉→动作化改写）、冲突密度、破折号清零

## 2026-08-08 — 正文续写 ch037-065（共 65/100 章落盘）

### 变更
- `build/content/chapters/ch037.nwd ~ ch065.nwd` 新增 29 章（ch037 补足终验，ch041-065 新写）
- 剧情推进：名单拼接（037）→ 军团前哨站铅箱（038）→ 双阵营勾结/保险柜续本（039-040）→ 旧塔调查/水泵房蹲守（041-042）→ 地鼠案/记忆对账（043-044）→ 马甲危机/眼睛再现（045-046）→ 铁砧帮渗透（047-055：观察→入帮→算盘→瘦子→圆规）→ 公会基层/清洁工十七号（056-059）→ 身份之网收束（060）→ 据点情报/旧徽章第七队（061-062）→ 夜市追丢/内鬼驴子（063-065）
- 新伏笔：旧徽章"第七队·守"（062）、驴子"是上面/公会的人"（064-065）、圆规找"死而复生的人"（057）
- 已提交 commit：2bcbdf8 + 4e83d22（ch001-037 及大纲体系）

## 2026-08-07 — 第一篇正文开写（ch001-037）

### 变更
- 正文开始：`build/content/chapters/ch001.nwd ~ ch037.nwd` 共 37 章已落盘
- 已通过质量门禁（quality_gate_v2）验证：ch001-036 全部 PASS（平均 81 分，质量优良）；ch037 已完成待终验
- 覆盖剧情：黄金三章机制展示（ch001-003）→ 神父线/荒野行者名单（ch004-010）→ 黑市清账/军用旧货/军团补给点（ch011-015）→ 借刀立威/钓鱼局/帕特里克归来（ch016-020）→ 指纹存档/时间线矛盾/铁砧帮渗透（ch021-030）→ 编号人聚居区/0017/圣骸买卖/名单拼接（ch031-037）
- 核心伏笔已埋：数据流之眼（ch010/ch027/ch028）、记忆编辑（ch005/ch022）、"守"字（ch008/ch015/ch036/ch037）、0017/实验体（ch031-034）、独狼起源造假（ch022/ch030）、《烬城地下结构图》出口（ch029）

### 写作机制说明
- 子代理模式（worker 分派）因会话级审批策略与模型响应超时不可用，改为父代理串行写作
- 每章 2000-3000 汉字，按质量门禁标准修复：字数/开头钩子（前500字触发词）/对话占比/Anti-AI 风格词（这说明/这就是/他感到/仿佛类）

### 验证
- `python build/scripts/quality_gate_v2.py --chapters 1-30` → 平均 81 分，全 PASS
- `--chapters 31-36` → 平均 69 分，全 PASS（ch034 修复后 77 分）



### 变更
- 清退旧小说《苟在异界长生久视》全部写作输出与中间状态（正文 2000 章 / 规划 / 设定 / 统计 / 记忆），保留全部系统层（skills、scripts、dashboard、director、rules、services、templates、docs/system、NovelForge、novelWriter 等）
- 以对话模式从零构建新书大纲体系（平台/赛道/核心概念/主线/10 卷骨架/人物/世界观/剧情线逐轮确认）

### 新增（新书《这具身份又死了》）
- `novel.SOUL.md` — 创作灵魂（四柱概念/主角/不死机制/阵营/十卷骨架/守墓人三转/写作规范/伏笔总表）
- `build/pages/framing.json` — 框架（logline/卖点/主题/基调 + 10 卷概要）
- `build/pages/arc-outline.json` — 卷→篇→章三级大纲（10 卷 × 2 篇 × 100 章，含卷 1 前 10 章细纲示范）
- `build/pages/plot-threads.json` — 10 条伏笔线（首/发展/揭晓/闭环节点 + 沿途提示）
- `build/pages/macro-architecture.json` — 2000 章宏观架构

## 2026-06-21 — 项目初始化

### 新增
- 项目管线初始化：目录结构、基础配置
- `build/dict/world.json` — 世界观设定（力量体系/地图/势力）
- `build/dict/characters.json` — 角色设定（主角+14名主要角色）
- `build/pages/volume-outline.json` — 67卷卷纲（第1版）
- `build/pages/macro-architecture.json` — 2000章完整架构
- `build/pages/plot-threads.json` — 9条剧情线设计
- `build/pages/framing.json` — 章节框架配置
- `build/pages/chapter-plans/` — 逐章细纲
- `build/content/chapters/ch001-ch003` — 前三章手写版
- `build/content/chapters/ch004-ch2000` — 批量生成版（bulk_generator_v2）
- `build/scripts/` — 25+ 管线脚本
- `build/output/` — HTML/DOCX/EPUB/TXT 导出
- `build/output/stats/` — 质量检测报告（ch001-ch999）
- `build/memory/` — 三层记忆系统
- `build/canon/` — 一致性档案
- `build/director/` — AI统筹规划
- `build/dashboard/` — Web仪表盘
- `build/workspace/` — 运行态管理
- `docs/arcs/arc-{1..4}/` — 分篇文档
- `docs/system/architecture.md` — 系统架构说明

### 创作规格
- 单章字数目标：2000-4000字
- 总规划：2000章 · 67卷
- 首发平台：待定

## 2026-06-24 — 质量优化阶段（P0-P2）

### 已完成
- `novel.MEMORY.md` 数据全面更新
- 质量检测覆盖：ch001-ch2000 全线覆盖（2000章）
- ch2000 终章修复：删除模板扩展污染
- ch001-ch003 恢复：从备份恢复
- `docs/changelog/global.md` — 创建

### 发现的问题
| 问题 | 影响 |
|------|------|
| 对话占比极低（术改造前） | 2000/2000 |
| 缺少章末钩子 | 1986/2000 |
| 节奏失控（ch015即元婴） | ch011-030 |

## 2026-06-25 — 前50章完整重写（新设定版）

### 完成
- ✅ **ch001-050 全部按新设定重写:** 纪元天道残魂·长生录（阴阳博弈盘）
- ✅ 力量严格遵守 **凡人期**（无越级/筑基/结丹）
- ✅ 风格统一：不杀人诛心 + 无厘头弄拙成巧
- ✅ 每5章一个反转块，前4弄拙第5成巧
- ✅ 残魂升级线：沉睡→闪烁→半醒→正式觉醒→完整对话
- ✅ 寿元机制：初始100点，增减逻辑对齐新设定
- ✅ 50章规划文档 `docs/arcs/arc-1/plan-ch001-050.md`
- ✅ 金手指定稿文档 `docs/system/golden-finger.md`

### 10个反转块速览
| 块 | 章节 | 核心反转 | 残魂状态 |
|----|------|---------|---------|
| 块1 | ch001-005 | 测试面板→撞掌门→仓库→账本→立功 | 沉睡 |
| 块2 | ch006-010 | 考核垫底→态度端正→提组长→后勤→反转 | 面板闪烁 |
| 块3 | ch011-015 | 当导师→教笨法→差生进步→教材→成名 | 半睡半醒 |
| 块4 | ch016-020 | 猎妖队→怕死选偏路→预判大师→枯木老人 | 第一句"你这怂包" |
| 块5 | ch021-025 | 站太直被点名→被迫发言→站队→政治新星 | 频繁吐槽 |
| 块6 | ch026-030 | 苏小蛮接近→双面板→藏书阁→枯木警告 | 提到"上一纪元" |
| 块7 | ch031-035 | **残魂正式觉醒**→发任务→拒绝→惩罚→弄拙成巧 | ⭐ 完整觉醒 |
| 块8 | ch036-040 | 阴阳博弈成形→讨价还价→临界任务→默契 | 双向操控 |
| 块9 | ch041-045 | 外门冲突→借刀杀人→**诛心初现**→数据暴涨 | 修复度10% |
| 块10 | ch046-050 | 面板99%→突破抉择→残魂秘密→高潮→离开宗门 | 🔥 修复度10%+规则感知 |

### ch050篇末高潮
- 后山禁地石碑：**"天道已死，传承者当立"**
- 残魂秘密揭晓一角（利用主角复活）
- 主角选第四路：离开青云宗
- 篇末钩子：主角第一次主动选择——不是跑路，是走自己的路

### 世界观完善
- `build/dict/world.json` v2.0 — 从"剑道独尊"完全重建为"长生纪"
- 卖点/主题/基调 三维度补充
- 5层界域体系（凡间界→超脱）
- 7大势力详细设定
- 67卷完整时间线

### 数据体系
- `build/dashboard/noveldb.py` — 统一数据模型（448行）
- 封装所有JSON CRUD + 版本管理 + 审核引擎
- Dashboard 完全基于 NovelDB，不再散乱读取

### 编辑器审核面板（新增）
- 综合评分卡片（字数/对话率/状态）
- 爽点检测（打脸/升级/获得宝物/身份揭晓等）
- 章末钩子分类检测（8种类型）
- 节奏分析（段落分布/张力切换）
- 待改进列表（分级显示ERROR/WARNING/INFO）

### ch011-100 规划
- 原有 arc-outline.json 仅3章有内容 → 补全为 **91/100章**
- 划分6个阶段：导师生涯→外门暗流→引气准备→引气入体→篇末高潮
- 每章含标题/场景/任务/剧情/出场角色

### ch011-030 正文重写
- 20章全部重写，替换原"元婴期/秒杀/越级"失控内容
- 力量重置为 **凡人→炼气一层**（慢节奏苟道流）
- 每章对话≥15%、章末有钩子、开头有悬念
- 新增角色：苏小蛮（双面板设定）、林轩（隐藏单灵根）、枯木老人

### Dashboard 修复
- 路由bug修复（/full 被通用匹配吞掉）
- 统计逻辑修正（written=优化数而非文件存在数）
- 同步警告移除
- 章节树展开到每章（可点击编辑）
- 设定页正确显示卖点/主题/基调

### 钩子补全
- ch007 章末钩子增强（监视/秘密关键词）
- ch010 章末钩子增强（接下来/究竟关键词）

## 2026-07-25 — Loop Engineering 管线审查与加固

### 新增
- `analysis/loop-engineering-audit-2026-07-25.md` — 写作管线审查报告。
- `build/scripts/nwd_utils.py` — 共享 `.nwd` 工具，统一章节解析、数字排序、范围过滤与原子写入。

### 变更
- `build/scripts/export_pipeline.py`：改为数字章节排序，`--chapters`、`--single`、`--output`、`--platform`、`--stats` 参数经 argparse 统一处理。
- `build/scripts/quality_gate_v2.py`：复用共享章节排序与范围解析，避免字符串排序导致的章节顺序偏差。
- `build/scripts/workflow_pipeline.py`：工作流数据库与章节文件改为原子写入；优化稿覆盖与最终发布前保留快照；子进程失败会返回错误状态。

### 修复
- 修复 `export_pipeline.py txt --chapters 21-25` 误导出全部 2000 章的问题；现在仅导出 ch021-ch025。

### 验证
- `python -m py_compile build\scripts\nwd_utils.py build\scripts\workflow_pipeline.py build\scripts\quality_gate_v2.py build\scripts\export_pipeline.py`
- `python build\scripts\quality_gate_v2.py --chapters 21-25`
- `python build\scripts\export_pipeline.py txt --chapters 21-25 --output build\output\exports\txt_range_test`
- `python build\scripts\workflow_pipeline.py --status 21`

## 2026-07-25 — Agent Git 推送规范

### 新增
- `README.md` 新增“Agent Git 工作流”段落，明确后续 agent 对项目做任何文件更改后必须 `git commit` 并 `git push origin main`。
- 固定远端仓库为 `https://github.com/SwainLeung/ai-novel`，工作分支为 `main`。

### 约定
- 修改前检查 `git status --short --branch`，必要时执行 `git pull --ff-only origin main`。
- 涉及功能、管线、正文批量处理或协作规则的变更，需要同步更新 `docs/changelog/global.md`。
- 若推送失败，最终回复必须说明失败原因、当前 commit hash、未推送状态和可继续执行的命令。

## 2026-07-27 — Arboris-Novel 能力整合

### 新增
- `build/rules/constitution_model.json`、`build/rules/constitution.json`：将世界观、创作约束和禁用内容集中为 Constitution 规则层。
- `build/services/`：新增角色状态、时间线、知识检索与章节上下文服务。
- `build/memory/longterm/foreshadowing.json`、`build/memory/project_memory_template.json`：补充伏笔账本和项目记忆模板。
- `build/scripts/integration_bridge.py`、`build/scripts/integration_demo.py`、`build/scripts/arboris_integration_demo.py`：提供整合桥接与演示入口。
- `build/scripts/constitution_migrate.py`、`build/scripts/nwd_conversion.py`：支持旧 `world.json` 迁移和 ChapterBlueprint ↔ `.nwd` 转换。
- `docs/future_arboris_integration_plan.json`：记录 LLM 语义一致性检查、流水线挂接、旧项目迁移和 novelWriter 深度集成计划。

### 变更
- `build/scripts/consistency_service.py` 完成四维度一致性检查：设定、角色状态、剧情逻辑和伏笔回收，并按 `CRITICAL/MAJOR/MINOR` 分级。
- 章节规划模板增加悬念密度、认知反转、伏笔操作等 ChapterBlueprint 字段。

## 2026-07-28 — AI-Nova 风格质量控制整合

### 新增
- `build/scripts/deepseek_style_integration.py`：11 条 Anti-AI 规则、模板词检测、DeepSeek API 检查和无 API 的 `dry_run` 模式。
- `build/scripts/chapter_wordcount_checker.py`：章节中文字符统计及 Markdown 正文提取。
- `build/scripts/preference_manager.py`、`build/memory/preferences/user-preferences.json`：跨会话创作偏好保存。
- `build/rules/golden_rules.py`：展示而非讲述、冲突驱动、悬念钩子三条黄金法则验证器。
- `skills/novel-writing-pipeline/ai_nova_integration/`：风格检测与质量审核模型、兼容桥接模块。
- `docs/chinese_novelist_integration_guide.md`：中文网文质量规则与现有管线的接入说明。

### 变更
- `build/scripts/quality_gate_v2.py` 已在章节质量门禁中接入风格检测：有 `DEEPSEEK_API_KEY` 时调用 DeepSeek，否则自动使用本地 `dry_run`。
- `skills/novel-writing-pipeline/SKILL.md` 补充 AI-Nova 组件目录、调用示例和能力状态。

## 2026-07-28 — 工作区盘点与维护优化

### 已整理
- 修正 AI-Nova 质量桥接脚本的模块路径、风格违规模型字段、报告列表初始化和旧拼写兼容。
- 修正偏好管理器默认路径，使其指向 `build/memory/preferences/user-preferences.json`。
- 修正偏好推荐列表的配额计算，以及质量报告 `passed` 字段错误写入二元组的问题。
- 将嵌套第三方仓库 `libs/ai-nova-assistant` 加入主仓库忽略规则，避免误跟踪其完整源码和自身 `.git` 目录。
- 修复 Arboris 演示脚本当前工作区版本缺失 `os` 导入的问题。

### 待整理
- `build/output/stats/ch021_quality.json`、`ch023_quality.json`、`ch024_quality.json`、`ch025_quality.json` 仍是工作区未提交的质量报告更新；应与对应质量门禁运行结果一起确认后提交。

## 2026-07-28 — 整体 Workflow 文档归档

### 新增
- `docs/system/workflow.md`：建立项目级分层 workflow 文档。
- 文档覆盖项目治理、宏观规划、章级设计、章节生产、人机协同、质量与一致性、记忆同步、导出交付和反馈回写。
- 新增 Mermaid 主流程、章节人机协同流程、质量门禁流程、Dashboard 聚合流程、记忆回写流程和导出发布流程。

### 约定
- 明确 6 步章节主流程：Step 1 AI 初稿 → Step 2 人工初审 → Step 3 AI 对比 → Step 4 AI 优化 → Step 5 人工审批 → Step 6 质量门禁与最终定稿。
- 区分已实现能力与未来规划，后续 workflow 变化按文档内维护约定同步更新。

## 2026-07-28 — Workflow 版本迭代约束

### 变更
- `docs/system/workflow.md` 升级至 `v1.1.0`。
- 增加 `MAJOR.MINOR.PATCH` 版本规则：流程节点、分支、门禁、状态、输入、输出或责任边界发生变化时，必须同步迭代版本并更新 changelog。

## 2026-07-28 — Anti-AI 内部评审 Gate

### 新增
- `build/rules/anti_ai_review_gate.json`：内部评审阈值配置。
- `build/scripts/anti_ai_review_gate.py`：合并风格风险、句式结构、重复率、短语多样性和黄金法则，输出一般 / 优秀 / 高级分级。
- `docs/system/anti-ai-review-gate.md`：GitHub 研究转化、Gate 标准、运行方式和维护约定。

### 变更
- `build/scripts/quality_gate_v2.py` 写入 `anti_ai_review_gate` 报告字段，并在一般级/阻断时追加内部评审问题。
- `docs/system/workflow.md` 从 `v1.1.0` 迭代到 `v1.2.0`，将 Anti-AI Gate 纳入质量主流程。
- Gate 配置从 `v1.0.0` 迭代到 `v1.1.0`，高级级别增加至少 1200 字、80 句的最小样本门槛。

## 2026-07-28 — Web UI 人工审核闭环

### 变更
- Dashboard 审核面板接入 `anti_ai_review_gate`：展示一般 / 优秀 / 高级、风险分、自然度分、黄金法则合规率和证据。
- 编辑器增加“提交审核并发布”按钮，发布前保存为“待审核版”，必须人工确认。
- 默认后端与 FastAPI 后端均提供 `/api/chapter/{ch}/review-gate`；后端发布接口重复阻断 `BLOCKED` / `GATE_ERROR`，避免绕过前端直接发布。
- `docs/system/workflow.md` 从 `v1.2.0` 迭代到 `v1.3.0`。

### 验证
- `python build\\scripts\\anti_ai_review_gate.py --self-test`
- `python build\\scripts\\anti_ai_review_gate.py --chapters 1-5`
- `python build\\scripts\\quality_gate_v2.py --chapters 1-5`

## 2026-07-28 — 整体系统 Workflow Mermaid 归档

### 变更
- 新增 `docs/system/workflow-overview.mmd`，作为整体系统主流程的 Mermaid 源文件。
- 主流程补齐：项目治理 → 宏观规划 → 章节生产 → 人工初审 → AI 对比/优化 → 质量门禁 → Anti-AI Gate → Web UI 人工确认 → 一致性检查 → 锁定同步 → 导出发布 → 反馈回写。
- `docs/system/workflow.md` 同步嵌入图和源文件维护约定。
- `README.md` 增加整体 workflow 和 Mermaid 源文件入口。
- `docs/system/workflow.md` 从 `v1.3.0` 迭代到 `v1.4.0`。

## 2026-07-28 — World Model 与上下文层

### 新增
- `build/scripts/world_model_adapter.py`：从现有世界观、角色、剧情线、时间线和伏笔数据构建统一 World Model。
- `build/scripts/continuation_postcheck.py`：对未知专名、未确认实体和 hidden 实体进行续写后检。
- `build/world_model/world_model.json`：首版归一化索引，当前包含 42 个实体、2 个体系、34 条关系。
- `build/workspace/context_manifests/`：章节上下文清单输出目录。
- `docs/system/world-model.md`：World Model、状态/可见性、上下文清单和后检说明。

### 变更
- Dashboard 设定页增加 World Model 摘要卡。
- 默认 Dashboard 和 FastAPI 后端增加 `/api/world-model`、`/api/chapter/{ch}/context-manifest`、`/api/chapter/{ch}/postcheck`。
- `docs/system/workflow-overview.mmd` 和 `docs/system/workflow.md` 将 World Model 上下文装配纳入主流程。
- `docs/system/workflow.md` 从 `v1.4.0` 迭代到 `v1.5.0`。
## 2026-08-10 — 章节质量守卫接入与前300章定向修复

- 新增 `build/scripts/chapter_quality_guard.py`，统一生成前置检查和可审计修复：字数恢复/压缩、开头钩子、模板表达、重复段落与句子处理。
- 新增 `build/scripts/repair_chapters.py`，支持按质量报告筛选目标，自动备份、并发修复和输出 JSON 审计记录。
- `write_next_chapters.py`、`writing_workbench.py`、`workflow_pipeline.py` 已接入守卫；Step 6 在硬阻断、字数失败或风格门禁失败时拒绝定稿。
- 改进开头钩子检测，减少对动作型、异常型开场的误报。
- 前 300 个逻辑章节（308 个分集）完成定向修复后复评：`BLOCKED=0`、字数失败 `0`、缺钩子 `1`，平均质量分 `83.8`，平均自然度 `72.3`，平均风险分 `20.5`。
- 所有分集仍保留 `needs_human_review`，自动化只负责降低硬风险，不替代人工定稿。

## 2026-08-11 — 第二轮高风险章节修复与交付复评

- 仅针对上一轮报告中风险分 `>25` 的 29 个分集执行定向修复，低风险分集未重复处理；过程保留逐批备份、审计 JSON 和运行日志。
- `ch260/ch272b` 的初始阻断已解除；复评后 `ch273a` 曾因压缩中间稿超长短暂阻断，随后压回 4733 字并解除阻断；最终 `BLOCKED=0`、字数失败 `0`。
- 308 个分集复评：平均风险分 `12.5`，平均自然度 `77.7`，平均质量分 `88.2`，`AI_APPROVED=257/308`，风险分仍超过 25 的分集 `19` 个。
- 重新导出前 300 个逻辑章节的 TXT、DOCX、HTML、EPUB：300 个逻辑章节、308 个分集；拆分集次保持可追踪且无缺失。
- 全量一致性检查扫描 300 个逻辑章节，`WARNING=0`；脚本编译检查通过。旧版 `quality_assess.py` 仍缺少 `build/workspace/tension_map.json`，列为后续测试债务。

## 2026-08-11 — 写作准入前置与人工升级方案化

- `chapter_quality_guard.py` 新增统一写作准入合同：剧情变化、人物选择与代价、前500字钩子、人类质感/节奏、交付完整性在生成提示词中前置约束。
- 质量报告新增 `remediation_plan`：记录 AI 修复动作、尝试上限、未解决问题、人工升级原因、A/B/C 可选方案和 5 步执行路线。
- `writing_workbench.py`、`write_next_chapters.py` 共享准入合同；`workflow_pipeline.py` 的 Step 6 在 AI 未批准时返回升级原因与方案，不再只返回“请人工复审”。
- 新增 `build/scripts/test_admission_contracts.py`，覆盖准入合同、AI优先修复、人工升级和 AI_APPROVED 不升级四个核心行为。
- 人工参与被定义为边界决策：当 AI 多轮失败、风险过高可能损失声音/事实，或问题涉及创作意图/章节边界时才升级；人工必须先选择局部修改、意图锚点重写或结构重排方案。

## 2026-08-11 — 受控随机临场模块与可转译梗库

- 新增 `build/scripts/story_variation_engine.py`：锁定 `core`、`character_choice`、`causal_result`、伏笔义务和未来揭示边界，只随机章节入口、压力、误判、社交摩擦、情绪反应、梗转译和结尾落点。
- `generate_full_story_outline.py` 为新粗纲写入 `variation_contract`；`writing_workbench.py` 与 `write_next_chapters.py` 在正文提示词中读取同一合同，避免粗纲被逐项播报成平铺直叙。
- 新增 `build/dict/meme_bank.json`：梗按情绪功能、转译方式、来源年份和状态管理；每章最多一个梗位，必须角色化/世界化，不得把热搜标签当旁白。
- 随机模块使用 seed 记录，既能临场发挥，也能在需要时复现某次生成路线。

## 2026-08-11 — 粗纲 novel 实体论契约接入

- 新增 `build/scripts/entity_outline_contract.py`，统一时间锚点、地点状态、稳定实体引用、实体/关系变化、事件影响和信息可见性字段。
- `compile_story_plan.py` 升级为 `v1.1.0`：新粗纲的状态前后值、因果映射、时间顺序和未来揭示边界错误会阻断；旧粗纲以 `legacy_inferred` 兼容运行并保留审计警告。
- `world_model_adapter.py` 新增章节计划上下文投影；`writing_workbench.py` 与 `write_next_chapters.py` 将允许变化实体、不可提前揭示信息和后续承接义务写入 prompt。
- 新增 `build/scripts/test_entity_outline_contract.py`，覆盖角色成长、关系变化、时间线、隐藏信息、因果映射和旧粗纲兼容性。
- 全量验证：`ch1-2000` 编译 `ready/errors=0`；实体论测试 6/6；全部脚本编译通过。旧粗纲仍需人工确认推断出的成长与关系是否符合作者意图，人工仅在 AI 回填/编译/抽样仍失败时升级。

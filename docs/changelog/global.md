# 全局变更记录 — 《这具身份又死了，完成任务的我依旧在基地重生》

> 历史记录（下）属于旧项目《苟在异界长生久视》：2026-08-07 已全部清退素材与中间状态（commit 665ad18），仅保留历史文本备查。

## 2026-09-07 — `nd260830` 候选草稿版本归档、对比与回滚

- 每次具名人工保存前，系统先把编辑前正文自动归档到 `drafts/candidate-versions/nd260830/`（kind=pre_edit，微秒级时间戳命名、带编辑序号/编辑人/说明/正文哈希），归档失败即中止保存（fail-closed），避免不可逆覆盖。
- Dashboard `/writing` 底部新增"候选版本历史与对比"面板：按章列出归档版本（时间、编辑人、说明、字数、基线/编辑前类型），可"与当前稿对比"（段落级增删统计与增删摘录）或"回滚到此版本"；回滚复用页面编辑人与说明，走既有保存同步链（md 写回 + 编辑审计 + Readiness 观察/历史 + 风格档案 + 下游刷新），全程 `candidate / not_canon`。
- 对 2026-09-07 现有 200 章候选盘面执行一次性基线归档（kind=baseline），此后任意人工改动都有"初始稿 → 当前稿"的完整可对比、可回滚版本链；基线不改变任何正文或 Readiness 状态。
- 新增 `/api/candidate-drafts/{chapter}/versions`、`/versions/compare`、`/restore`、`/api/candidate-versions/overview`；`test_candidate_version_archive.py` 覆盖 保存→归档→两次改写→对比→回滚→基线 的端到端往返；与其余回归全部通过。

## 2026-09-07 — `nd260830` Dashboard AI 产出统计面板

- Dashboard（`/writing` 页面底部）新增 **AI 产出统计** 面板：显示自动生成候选草稿的汉字总数、均值/中位数/P25–P75/标准差，按卷一自动稿、卷二自动稿与人工编辑稿分组；人工编辑稿单列，不污染 AI 统计口径。
- 生成入口（卷一/卷二批量与 100 章领先补稿）自本版起逐章记录真实耗时与字数到 `{project_id}__ai-generation-metrics.jsonl`（kind=generation），面板按批次展示新增字数、耗时与每分钟输出；历史批次落盘于同秒、无计时痕迹，明确不估算。
- 提供合成基准（kind=benchmark，dry-render 196 章实测 1ms 级，说明确定性模板不构成速率瓶颈；启用 LLM 生成后该处即为真实创作速率）与盘面基线（kind=snapshot，2026-09-07 基线 168,551 汉字），面板显示自基线的字数增量。
- 新增 `/api/output-metrics` 只读端点与 `candidate_output_metrics.py`；`test_candidate_output_metrics.py` 与既有回归全部通过；所有资产仍为 `candidate / not_canon`。

## 2026-09-07 — `nd260830` 人工写法学习升级：档案 v2、修订增量与回填

- **保存/确认统一观察路径**：Dashboard 保存人工编辑与具名确认共用同一条提取链路；保存时留存编辑前正文，审计 JSONL 增加 `previous_body` 与前文长度，支持重放式修订学习。
- **修订增量信号（diff 级学习）**：每次具名保存提取删除/新增字数、段落增删、改写比、被删片段中的 AI 模板词与内心独白命中；Readiness 记录新增 `author_revision_history`（上限 40 条）与 `revision_delta_candidate`。
- **风格档案 v2**（`author-style-profile-candidate-v2`）：维度从 4 个统计量扩为句长分布（含标准差）、段长中位、对白段占比、均句对白长度、开场/收束模式计数、外化通道（动作/环境/生理/感官）与内心独白/AI 模板信号；粒度支持分卷分段（`segmentations.per_volume`），并新增 `learning_signals` 编辑方向聚合与 `observations_summary` 样本摘要。
- **自动补稿由档案驱动**：候选领先补稿按档案选择开场/收束模式、段落配比与句长目标生成骨架，outline 记录 `style_execution` 说明本次用到的档案决策；仍为确定性模板、`candidate / not_canon`。
- **回填工具**：`author_feedback_candidate_pipeline.py --backfill-observations` 从具名人工编辑稿补齐缺失观察（幂等）。已对 `nd260830` 执行：第 4 章观察补齐（09-02 人工编辑时学习链路尚未接线），档案重建为 v2，样本 1–4 章；不回写锁定 Readiness 简报、不覆盖人工稿。
- 回归：`test_author_feedback_candidate_pipeline.py`（含 v2 断言与回填测试）、`test_golden_three_candidates.py`、`test_candidate_volume_readiness.py`、`test_volume_one_candidate_workflow.py`、`test_candidate_content_quality.py`、`test_adaptation_first_candidate.py` 全部通过；所有资产仍为 `candidate / not_canon`。

## 2026-09-03 — `nd260830` 黄金三章分层系统揭露

- 按人工指令调整第 1–3 章候选草稿与两份详细纲要：第 1 章只揭示恶名续命与未知的第二种人心反馈；第 2 章揭示善意转化修为并引出魏无极残卷；第 3 章才完整揭示双身份同场边界、探索点、残篇补全条件、末法倒计时与前三条探索任务。
- 第 1 章只定点替换系统说明段，保留已人工改写的质子府冲突、福伯、暗道和蒙面救人基础；三章稿和纲要仍全部保持 `candidate / not_canon`。
- README、CHECKLIST 与机器 checklist 已同步该分层揭露合同及其验证证据；没有改变锁定 Readiness 简报、正式正文、canon 或发布状态。

### 验证

- `test_golden_three_candidates.py`、`test_candidate_content_quality.py`、`test_volume_one_candidate_workflow.py` 与卷一候选流程审计均通过；运行中的 Dashboard API 已验证可返回这三章的同步纲要和候选草稿。

## 2026-09-02 — 旧书归档与候选创建质量门禁

- 将 `legacy-current` 标记为 `archived`，其 508 篇正式章节迁入 `archive/legacy-current-20260902/content/chapters/`；旧书不再参与活跃 Dashboard、生成、审核、发布或仓库级活跃治理。旧版桌面启动器现统一启动 `nd260830`，并移除启动脚本中的硬编码密钥。
- 新增候选创建质量门禁：详细纲要的目标/人物变化/钩子不得整段重复；候选草稿必须达到最小长度，拒绝 `TODO`/待补/占位等标记、生成元叙事泄漏、跨章长段复用及高相似相邻章。
- `nd260830` 第 5–200 章未人工编辑候选纲要和草稿已按章节差异化场景重建；第 1、4 章人工改写稿未覆盖。所有改写仍为 `candidate / not_canon`，不改锁定 Readiness 简报、canon、正式正文或发布状态。

## 2026-09-02 — 根目录当前写作 Workflow Mermaid 图谱

- 新增根目录 `workflow/`：分别以纯文本 Mermaid 源码描述治理/多作品路由、`nd260830` 候选写作闭环、正式工作稿与发布边界、Dashboard 与桌面入口。每张图可独立渲染，并由 `workflow/README.md` 标明范围和同步规则。
- 图中明确候选资产全程为 `candidate / not_canon`，`NOVEL-P1-006` 的候选→正式工作稿桥接仍为待接通状态；在此之前 `/workbench` 是安全页，候选不得自动写入 `content/chapters/`、canon 或发布流程。
- README、Checklist、机器 checklist 和 STATUS 同步引用该图谱，避免当前 UI、治理状态和写作边界发生文档断链。

## 2026-09-02 — D 盘 AI Agent Governance 仓库级治理

- 新增 `repository_governance_audit.py`，由 `D:\AI Agent Manager` 控制平面记录路由、轨迹和检查点，并汇总已登记项目的结构与 Readiness 治理状态。运行报告和项目审计事件均在忽略的运行目录内，不改写正文、canon、发布状态、人工确认哈希或项目注册表。
- `candidate / not_canon` 的锁定 Readiness 如因后续候选规则迁移而产生简报哈希漂移，现明确分类为 `locked_candidate_policy_revision_hash_mismatch`：项目状态为 `needs_attention`，必须具名人工重新确认；系统不再把这类记录误报为普通阻断，也绝不静默修复锁定哈希。
- 仓库级审计的实际结果为 `needs_attention`：`legacy-current` 有 21 条失败 Readiness；`nd260830` 有 200 条待具名重新确认的候选规则漂移；`alpha-novel`、`beta-novel` 是未登记目录，需人工选择注册或归档，系统不会自动归属或删除。

### 验证

- `test_agent_governance.py` 覆盖候选生成记录的归属来源、候选规则漂移与锁定边界；`test_repository_governance_audit.py` 覆盖聚合状态、人工处理项和忽略运行报告。

## 2026-08-29 — AI Agent Governance 加固

### 变更

- 新增项目级 AI 任务治理账本、运行锁、实时检查点和完整性审计；所有记录位于忽略的工作区运行状态，不会改写正文、canon 或人工审阅文件。
- Readiness 全量建库由独立批处理执行，Dashboard 仅读取持久化数据库；AI 输出必须完整、可解析，并在人工确认后与锁定的写作检测状态建立哈希绑定。
- 候选梗审计检查其阶段、历史、`not_canon` 边界和软注销状态；任何不一致都会在治理审计中显式报错。

### 验证

- 新增治理账本/锁/审计回归测试，并复跑 Readiness、候选生命周期、历史内容登记、Dashboard 控件和 AI JSON 容错测试。

## 2026-08-29 — README/变更日志同步与安全回归复核

### 文档

- README 更新为当前 Workflow 审计、P0 执行加固、P1 生命周期/候选隔离和导入线边界的入口说明，并将“最新更新”推进至 2026-08-29。
- 本记录补充可复现的质量验证范围；它只证明下列合同与脚本检查通过，不宣称已完成会改写现有作品产物的全链路验收。

### 验证

- 19 个已修改 Python 文件通过 `py_compile`。
- 17 项安全回归通过：梗库校验与梗候选/连续性/审核/关联、命名注册、准入合同、实体大纲、manifest、项目上下文/命名/资产路径、章节生命周期、候选生命周期、跨项目隔离、思路要素和 HITL。
- `validate_meme_bank.py` 确认候选池为 6,485 条、6,485 个唯一 ID、20 个分类，结构错误为 0。
- 未运行 `integration_test.py`：它会直接写入章节与导出目录，当前工作区已含大量待处理作品产物；完整生成→审阅→同步→定稿→导出的端到端验收仍须在隔离 fixture 或人工批准的副本中执行。

## 2026-08-28 — 整体 Workflow 审计与执行弱点评估

### 变更

- 梳理并记录项目治理、Director 规划、规划 manifest、章节生产、HITL 双栏编辑、质量门禁、记忆/实体回写和导出发布的实际流程。
- 在 `README.md` 增加推荐执行顺序、入口边界、状态安全原则和盲点/执行弱点评估表。
- 在 `TODO.md` 增加整体 Workflow 审计 checklist，区分已验证、P0 加固、P1 数据合同/端到端验证和 P2 运维可观测性。
- 明确原生创作线是当前可验证主线，导入线是可选建设线；导入“可读取”不等同于导入线已完成规划到正文的闭环。

### 已确认风险

- P0：工作台和 Dashboard 存在直接写入 `status:final` 的入口，未全部复用统一定稿前置检查。
- P0：Dashboard 同步调用未严格检查子进程返回码，可能在回写失败时仍标记已同步并继续发布。
- P0：多作品上下文尚未完整贯穿梗连续性、梗审核和命名注册模块；部分模块在导入时固定仓库根目录。
- P1：定稿、质量报告、同步标记、发布标记、回写和导出之间缺少统一事务边界；`meme_usage` 仍依赖显式结构化证据；Director checkpoint 缺少来源和版本证明。
- P1：现有回归以单元/契约测试为主，尚未证明原生、导入、跨项目、API/UI、失败恢复和导出链的端到端一致性。

### 验证

- 通过：`test_name_registry.py`、`test_meme_association.py`、`test_meme_continuity.py`、`test_meme_review.py`、`test_meme_bank.py`、`test_entity_outline_contract.py`、`test_admission_contracts.py`、`test_manifest_contract.py`、`test_project_context.py`、`test_project_naming.py`。
- 本次未运行会改写当前作品产物的集成测试；`integration_test.py` 使用模拟正文并直接写入章节/导出目录，已列入临时项目 fixture 重构项。
- 本次只更新文档和 checklist，未对上述代码风险做自动修复，也未改变现有用户工作区文件。

## 2026-08-28 — P0 执行链第一轮加固

### 修复

- 工作台和两个 Dashboard API 不再允许直接写入 `status:final`；定稿必须经过统一质量 preflight，发布版本还必须提供人工确认。
- Dashboard 发布改为统一 preflight → 同步/回写 → 导出 → final；同步或导出失败会立即停止，不再继续推进发布状态。
- `sync_single_chapter` 与 FastAPI `/api/sync` 均检查 `update_from_chapter.py` 返回码；草稿保存和 AI 生成不再把章节标记为已同步。
- `update_from_chapter.py` 支持 `--project-id`/`--project-root`，按选定项目读写 memory、角色、伏笔、规划和质量统计，并支持 canonical 章节文件名。
- 梗库、梗连续性、梗关联、梗审核、命名注册和 variation 改为运行时解析项目级创意资产路径，避免模块导入时复用旧作品数据。

### 验证

- Python 编译检查通过。
- 新增项目创意资产路径回归测试；既有梗、命名、实体、准入、manifest、项目上下文、HITL 测试继续通过。
- 未运行会批量改写当前作品正文的集成测试；完整跨项目和 UI/API 端到端回归仍在 TODO 中。

## 2026-08-28 — P1 生命周期与隔离回归补强

### 变更

- 章节生命周期合同补充 `local_quality_debt`，并将 `continue_with_warning`、`defer_and_continue`、可修复义务缺口等非阻断质量状态映射到独立的局部债务状态；它们不会伪装成通过，也不会误升级为全局阻断。
- 增加临时 A/B 项目隔离回归：运行时切换项目后，梗库、谐音池、人物/设定绑定、命名注册、正文梗候选和生命周期日志均保持项目内闭合。
- 增加 `candidate_lifecycle.py`：统一候选接受、编辑、拒绝、隔离、撤销、替换和显式转正合同；默认仍保持 `not_canon`，并输出可持久化的项目级审计事件。
- 更新 TODO 对第二轮已落地能力和剩余边界的标记，明确导入候选尚未接入规划 manifest、卷章约束、查重、导出和完整事务链。

### 验证

- `test_chapter_lifecycle.py`：生命周期枚举、局部质量债务、定稿/发布转移和事件日志通过。
- `test_cross_project_isolation.py`：A/B 临时项目创意资产和生命周期日志无交叉通过。
- `test_candidate_lifecycle.py`：候选默认不转正、显式转正可撤销、拒绝不得进入 canon 通过。
- 完整生成→审阅→同步→定稿→导出的跨项目端到端矩阵仍未完成，不能以本轮隔离回归替代整体验收。

## 2026-08-28 — 网络梗语义候选池扩展

### 变更

- 梗素材扩展为 6485 条候选，按情绪反应、自嘲失败、社交尴尬、职场、恋爱、游戏、科技、剧情结构等 20 类组织。
- 每条候选都带有剧情触发条件、适用与避用场景、题材适配、转译建议和风险等级，便于按章节上下文筛选。
- 候选只提供给 AI 进行语义转译，不直接复制网络表达，也不会自动写入正文 canon；单章仍最多使用一个梗位。
- 变体合同支持按分类、触发 ID、题材标签和风险上限筛选，并记录候选池大小供审计。

### 验证

- `build/scripts/validate_meme_bank.py`：6485 条、6485 个唯一 ID、20 类，结构校验通过。
- `build/scripts/test_meme_bank.py`：候选完整性、结构化筛选、触发条件和 canon 隔离测试通过。

### 人物连续性

- 新增角色级 `meme_usage` 证据跟踪：记录章节、角色、梗族、表达载体、转译方式、观察者和正文证据。
- 同一语义功能跨章节持续出现时，形成 `incidental`、`emerging`、`established` 三档暂定人物隐性标签，并注入章节写作上下文。
- 连续复用、窗口内过量消费和缺少角色绑定会进入局部连续性警告；候选梗不会因此自动成为 canon 或固定口头禅。

### 密度、契合度与审核容忍度

- 新增章节、篇、卷、角色四层梗消费密度检查，避免单章堆梗或人物过度依赖同一语义功能。
- 新增结构化契合度评分，综合触发条件、角色连续性、题材/分类适配和转译证据。
- 支持 `strict`、`balanced`、`lenient` 三档审核容忍度；低契合或超密度只在当前梗审核中提示/复核/阻断，不升级为全书流程阻断。

### 戏剧效果分类

- 梗候选新增独立效果轴，区分喜剧、尴尬、强烈对比、情景冲突、反讽、张力缓冲、人物塑造、伏笔承载、关系温度和震撼。
- 每条候选记录主效果、效果标签、轻/中/强强度和推荐呈现载体，可按效果组合筛选。
- 契合度审核增加效果对齐项，避免只看题材或梗名相似，却把喜剧素材误放进严肃冲突或把尴尬素材误放进高潮宣言。

### 人物绑定与相似候选

- 新增人物/设定梗绑定注册表：角色可以拥有偏好梗族和戏剧效果，基地、城邦、阵营等设定也可以携带自己的表达纹理。
- 推荐器会把绑定偏好与角色隐性标签、章节触发条件和题材适配合并排序，并提供推荐理由。
- 每个候选梗可展开同梗族场景变体和结构化近邻池，便于替换过密、过熟或不适配的表达；推荐结果仍需审核，不自动成为 canon。

### 谐音命名候选

- 新增人名、地名、事件名谐音候选池，可生成正式名、俗称、黑话名和事件简称的备选关系。
- 谐音候选与普通表达梗分池管理，推荐时保留实体绑定、语义偏移、戏剧效果、触发条件和风险。
- 命名候选仍需作者或 AI 审核确认，不会自动替换正式实体名称或进入世界观 canon。

### 命名统一性与生命周期

- 新增实体命名注册表，覆盖主角、配角、阵营、势力、地点和事件，分层管理正式名、代号、称号、别名、俗称与谐音候选。
- 名称生成器输出结构化 AI 候选合同；注册时检查跨实体冲突，注销采用软删除并保留替换关系与审计历史。
- 正文上下文会同时携带正式名称和活动别名，候选名称仍处于审核状态，不会自动改变 canon。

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
## 2026-08-29 — AI Readiness 治理加固

- Readiness 建库改为原子落盘（临时文件写入后替换）；Dashboard 读取不会因生成器写入窗口取得半截 JSON。
- 数据库更新竞争会短暂重试，仍未完成时返回可重试状态，页面不会把它误报为 Dashboard API 失效，也绝不在加载时调用 AI。
- 修复定稿门禁优先级：质量门禁子进程失败现在先于 Readiness 检查明确阻断定稿。

## 2026-08-29 — 新书 10 卷初设 Dashboard 与人工选择门禁

- 为 `nd260830` 新书加入独立的 `/blueprint` Dashboard（端口 `8767`），与旧书 Dashboard（`8765`）及新书创建台（`8766`）并列运行，所有数据保持项目级隔离。
- 新增 `initial_book_blueprint.py`：生成 10 卷 × 每卷 100 章的初步设定候选，并明确标记为 `candidate / not_canon`。
- 只有具名人工审核者选择某一候选卷后，系统才允许继续生成粗纲和伏笔候选；未选择时 API 明确拒绝推进，且不创建正文、不自动转正 canon。
- 新增初设候选生成的聚焦回归测试；`NOVEL-P1-004` 继续保持 `in_progress`，下一动作是人工在 Dashboard 中选择一卷。
- 初设页同步展示候选世界观和力量体系；它们保持 `candidate / not_canon`，与十卷蓝图一起接受人工审阅。
- 新书根入口在未选卷时重定向到初设页，`/writing` 与 `/index.html` 返回锁定页；只有具名人工选卷后才开放写作 Dashboard。旧书 Dashboard 行为不变。

## 2026-08-30 — `nd260830` 初设候选实际推进

- 具名审核者 `hao` 在初设 Dashboard 选择第 1 卷，并显式推进生成全书 1000 章粗纲候选与 20 条伏笔候选。
- 实际产物写入 `projects/nd260830/planning/nd260830__rough-outline-candidates.json` 和 `projects/nd260830/memory/longterm/nd260830__foreshadowing-ledger.json`；均保持 `candidate / not_canon`。
- 写作入口在选择后已验证可访问；这不代表正文自动生成，也不构成 canon 转正或发布批准。

## 2026-08-30 — `nd260830` 写作入口修复

- 修复旧 Dashboard 的卷列表渲染变量未初始化问题，避免加载时抛出前端异常。
- `project-v2` 新书的 `/writing` 改为新书专用写作中心：展示已选卷、100 条候选章纲、候选冲突/钩子和伏笔数量，不再将旧书空规划页直接作为主入口。
- 新增 `/api/writing-plan`，只读取当前项目的已选卷候选规划；`/workbench?chapter=N` 保留完整章节编辑入口。
- `NovelDB` 在 project-v2 尚未存在传统 arc-outline 时，从初设候选蓝图回退构建 10 卷、1000 章进度数据；旧书上下文不受影响。

## 2026-08-30 — `nd260830` 第 1 卷 Readiness 候选建库

- 新增 `candidate_volume_readiness.py`：由已选第 1 卷的 100 条候选粗纲生成逐章 5W1H、叙事约束、风险提示和人工审阅目标。
- 100 条实际候选已写入 `nd260830__human-writing-readiness.json`，写作中心通过 `/api/volume-readiness` 展示候选、确认和锁定计数。
- 所有记录明确为 `candidate / not_canon`；本轮没有调用外部模型、没有自动确认、没有锁定 `writing_detection`、没有生成正文。

## 2026-08-30 — `nd260830` 人工指令黄金三章候选

- 按人工指定条件建立第 1–3 章候选：《恶名囚徒》《死敌同席》《一人两账》。梁飞凡是受困魏都的梁国质子，白日以恶人面相示人，夜里假扮与自己“对立”的蒙面江湖大侠。
- 三章候选在开局、身份反转与钩子中依次引出、试用和升级善恶值两本账的代价；“二者实为同一人”保持为读者可追踪、角色不可全知的候选信息边界。
- 指令同时写入第 1–3 章 Readiness 候选；没有自动确认、没有锁定写作检测、没有生成正文或 canon。

## 2026-08-30 — `nd260830` 黄金三章候选草稿

- 基于具名审核者 `hao` 对第 1–3 章 Readiness 的确认，三章已进入 `writing_detection: locked`，仅用于本次候选写作范围。
- 新增《恶名囚徒》《死敌同席》《一人两账》的详细粗纲，以及存放在 `drafts/candidates/` 的三份候选草稿；没有覆盖 `content/chapters/`。
- 草稿持续标记 `candidate / not_canon`，不等于定稿、发布或设定转正；第 4–100 章仍须逐章具名确认。

## 2026-08-30 — `nd260830` Dashboard 展示黄金三章资产

- 新增 `/api/golden-three/dashboard`：只读返回黄金三章详细粗纲与三份候选草稿，不提供 canon、发布或正文状态写入。
- 新书 `/writing` 增加“黄金三章详细粗纲”和“黄金三章草稿”面板，草稿以章节标签切换展示。
- 页面与接口已验证为 3 条详细粗纲、3 份候选草稿，状态保持 `candidate / not_canon`。

## 2026-08-30 — `nd260830` 第 1 卷前 100 章候选生成

- 在具名审核者 `hao` 的批量确认后，第 1 卷 100 条 Readiness 已全部进入 `writing_detection: locked`。
- 新增 `generate_volume_one_candidate_drafts.py`，保留前三章的人类指令版草稿，并补齐第 4–100 章的 97 条详细候选章纲与候选草稿；第 1 卷现有 100 条详细候选章纲、100 份候选草稿。
- 写作中心新增 `/api/volume-one/drafts`，可读取前 100 章候选草稿并按章节切换浏览；所有数据继续保持 `candidate / not_canon`，没有覆盖正式正文、没有发布。

## 2026-08-31 — `nd260830` 第 1 卷文档与状态同步

- 复核第 1 卷的实际候选资产：100/100 条 Readiness 已由 `hao` 确认并锁定，且对应 100 条详细候选章纲、100 份候选草稿均存在。
- README、Checklist 与项目状态记录已统一为同一事实来源；此前状态证据中“0 人工确认、0 锁定”的陈旧表述已更正。
- `NOVEL-P1-005` 保持完成，`NOVEL-P1-003` 继续为 `in_progress`；所有 `nd260830` 资产持续为 `candidate / not_canon`，没有 canon 或发布状态变更。

## 2026-09-01 — `nd260830` 第 1 卷复核同步

- 再次运行第 1 卷 Readiness、黄金三章和 Dashboard 蓝图入口的聚焦验证，均通过。
- 复核产物计数保持不变：100 条 Readiness、100 条 `hao` 确认、100 个写作检测锁定、100 条详细候选章纲与 100 份候选草稿。
- 本次只更新文档与状态的新鲜度；`NOVEL-P1-005` 仍为 completed，`NOVEL-P1-003` 仍为 in_progress，候选资产没有 canon、定稿或发布迁移。

## 2026-09-01 — `nd260830` 第 1 卷候选工作流断链审计与对照面板

- 新增 `audit_volume_one_candidate_workflow.py` 与回归测试：逐章审计 Readiness、详细粗纲和候选草稿的存在性、章节/标题关联、具名确认、写作检测锁定和 `candidate / not_canon` 边界。
- `/api/volume-one/workflow` 聚合 1–100 章的只读对照数据；新书写作中心改为按章节展示 **Readiness → 详细粗纲 → 候选草稿** 三栏，消除“黄金三章”标题对 100 章草稿查看的误导。
- 兼容尚未重启的本地旧服务：前端会从原有逐章 Readiness 和候选草稿接口只读拼装同一对照包。实际 `nd260830` 审计结果为 100 章、0 错误；未发生正文、canon 或发布迁移。

## 2026-09-01 — `nd260830` 新版 Dashboard 端口切换

- 将 `nd260830` 的项目级 Dashboard 运行时入口从 `8767` 切换到 `8768`，避免与仍在运行的旧服务互相干扰。
- 新实例已验证：`http://127.0.0.1:8768/writing` 直接返回新版对照页面，`/api/volume-one/workflow` 直接返回 100 章聚合候选链。
- 旧 `8767` 实例保留为兼容服务；它不再是新版 Dashboard 入口，也没有发生正文、canon 或发布迁移。

## 2026-09-01 — `nd260830` 100 章候选草稿侧边栏与人工编辑

- 写作中心改为左侧固定显示第 1–100 章候选草稿目录；选择章节后，右侧展示 Readiness、详细粗纲、草稿状态和可编辑候选正文。
- 新增 `PUT /api/volume-one/drafts/{chapter}`：要求具名编辑人和修改说明，只保存到 `drafts/candidates/`，并记录候选编辑 JSONL 审计；不写正式正文、不转 canon、不发布。
- 新版可编辑 Dashboard 运行在 `http://127.0.0.1:8769/writing`。接口已验证拒绝无效章节保存，未对既有真实草稿做测试性写入。

## 2026-09-01 — `nd260830` 候选/正式工作台断链审计

- 确认 project-v2 的旧 `/workbench` 实际加载旧书编辑器，缺少候选草稿到项目隔离正式工作稿的转入、hash 谱系、差异合并和回滚机制。
- 修复候选再生成覆盖风险：带人工编辑标记的候选草稿会被保留；工作流审计新增草稿 `project_id` 校验，防止跨项目草稿混入。
- 对 project-v2，`/workbench` 改为正式工作台待接通安全页，阻止误入旧书编辑器。该缺口登记为 `NOVEL-P1-006`；新版安全入口运行在 `http://127.0.0.1:8770`。

## 2026-09-01 — `nd260830` 第2卷 101–200 章候选生成

- 新增 `generate_volume_two_candidate_assets.py`：按第1卷相同候选边界生成第2卷 101–200 章的 100 条 Readiness、100 条详细候选章纲和 100 份候选草稿。
- 具名审核者 `hao` 的本次生成指令被记录为批量确认，100 条记录均进入 `writing_detection: locked`；第2卷审计结果为 100 章、0 错误。
- 所有第2卷资产保持 `candidate / not_canon`，未复制到 `content/chapters/`，未转 canon 或发布；当前 Dashboard 多卷浏览仍待后续接入。

## 2026-09-01 — `nd260830` 善恶值纯增益与双身份互斥规则

- 将第 1–2 卷的候选规划、Readiness、详细纲要和 200 份候选草稿统一迁移为 `pure_gain_v2`：明面恶质子身份的恶名值只兑换寿命，暗面蒙面大侠身份的善意值只兑换修为，系统只提供正向结算。
- 双身份不可同时现身；同一时空或事件可以在不同阶段留下两张身份的因果纠葛。身份风险来自人物行动与线索，不由系统数值施加惩罚。
- 回归通过：黄金三章、第一卷工作流、第二卷批次、Dashboard Readiness UI、两卷候选审计与跨卷 Readiness 审计均通过；候选资产仍为 `candidate / not_canon`，没有写入 `content/chapters/`。

## 2026-09-02 — `nd260830` 人工改写学习与 100 章候选领先补稿

- 人工保存候选改写后，系统自动提取候选人物/场景锚点、开头/结尾证据、人称、平均句长、对白密度与标点偏好，作为同章 Readiness 的候选观察；已锁定的人工确认简报不会被自动改写。
- 仅从当前项目具名人工改写的候选稿建立作者风格画像，用于后续候选稿的叙述人称、句式节奏、对白密度和锚点选择；不读取其他作品，也不复制或覆盖人工文本。
- 新增显式“确认本章人工改写”动作。每累计 10 章确认稿时，系统只在候选领先量低于 100 章时补齐缺失的候选 Readiness、纲要与草稿；补稿保持 `candidate / not_canon`，不锁定 Readiness、不写入 `content/chapters/`、不转 canon 或发布。

## 2026-09-02 — `nd260830` 动漫 / 短剧 / 漫剧改编优先候选合同

- 建立候选改编合同：黄金三章直入困境、冲突和钩子；镜头化动作、具体场景、对白与情绪外化优先；长内心独白和先讲设定后发生事件列为预警项。
- 角色审阅新增可选角标签、极致反差、可视化标志物与标志性行为；节奏按三章小爽点、十章大转折，并要求各卷既可拆为强冲突单元，又服务贯穿主线。
- 十卷初设卡新增人工维护的市场遴选评分轴：格式适配、开篇钩子、镜头可视化、角色传播、节奏、单元拆分、主线延展与制作成本；不将短期市场判断自动写为设定或 canon。
- 200 条现有候选 Readiness 均附加改编审阅提示；Dashboard 新增改编可落地性面板。候选资产没有变为正式正文、canon 或发布内容。

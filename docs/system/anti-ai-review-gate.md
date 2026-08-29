# Anti-AI 文字内部评审 Gate

> 面向网络小说正文的内部质量评审，不是作者身份鉴定器，也不保证任何外部平台检测结果。

## 1. 目标

现有管线已经有 Anti-AI 规则、DeepSeek 风格检测和黄金法则，但此前它们主要以“问题列表”存在，缺少统一的分级出口。本 Gate 将多种信号合并为可审计结果：

- 风险分：规则命中和风格检测风险，越低越好；
- 自然度分：风险反向分、句长波动、短语多样性、重复率和黄金法则合规率；
- 级别：一般、优秀、高级；
- Gate：`BLOCKED`、`GENERAL_REVIEW`、`HUMAN_REVIEW`、`ADVANCED_REVIEW`。

## 2. GitHub 研究转化

本 Gate 借鉴了以下开源项目的结构化思路，未复制其代码：

| 项目 | 可借鉴方向 | 在本项目中的落点 |
|---|---|---|
| [harshaneel/humanize](https://github.com/harshaneel/humanize) | 多信号评分、证据片段、置信度、检测与改写分离 | `risk_score`、`evidence`、Gate 与人工复审分离 |
| [brandonwise/humanizer](https://github.com/brandonwise/humanizer) | 规则命中 + burstiness、词汇多样性、重复统计 | `anti_ai_review_gate.py` 的结构统计 |
| [conorbronsdon/avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing) | detect-only、edit-in-place、声音配置和迭代复审 | 当前 Gate 默认只检测；返工仍由 Step 4 执行 |
| [op7418/Humanizer-zh](https://github.com/op7418/Humanizer-zh) | 中文化的 Anti-AI 写作规则 | 与现有中文模板词、黄金法则合并 |

这些项目的共同启示是：检测结果应带有可解释信号和证据，不能只输出一个不可审计的“AI 率”。同时，任何规则型检测都存在误报、漏报和跨领域失效，不应把内部评级写成作者身份结论。

## 3. 分级标准

阈值配置位于 `build/rules/anti_ai_review_gate.json`，代码位于 `build/scripts/anti_ai_review_gate.py`。

| 级别 | 风险分 | 自然度分 | 黄金法则 | 用途 |
|---|---:|---:|---:|---|
| 一般 | ≤60 | ≥55 | ≥0.34 | 可进入内部流程；必须人工润色和复评 |
| 优秀 | ≤40 | ≥70 | ≥0.67 | 可进入正式人工复审，重点看声音、细节和事实 |
| 高级 | ≤25 | ≥82 | 1.00 | 至少 1200 字、80 句；高标准候选稿，仍需人工确认后才能定稿 |

以下情况直接 `BLOCKED`：

- 风险分 ≥75；
- 命中至少 1 个 critical 违规；
- 自然度分 <45。

“高级”不是“绝对人写”或“外部检测必过”，而是内部多个信号同时达到高门槛。

## 4. 评审信号

### 4.1 风格规则信号

复用 `deepseek_style_integration.py`：

- 11 条 Anti-AI 规则；
- 高频模板词和解释型表达；
- 段尾升华、过度总结、功能性对话等模式；
- 有 `DEEPSEEK_API_KEY` 时可使用 LLM 检查，否则使用本地 `dry_run`。

### 4.2 结构统计信号

本地 Gate 计算：

- 句长均值与变异系数（CV）；
- 中文二字片段多样性；
- 重复句比例；
- 结构综合分。

这些指标只能作为编辑提示。小说本来就可能有刻意重复、短句爆发或风格化节奏，因此必须结合上下文人工判断。

### 4.3 写作质量信号

复用 `GoldenRulesValidator`：

1. 展示而非讲述；
2. 冲突驱动剧情；
3. 悬念承上启下。

## 5. Gate 输出

```json
{
  "gate": "HUMAN_REVIEW",
  "level": "优秀",
  "risk_score": 32,
  "naturalness_score": 74,
  "golden_compliance": 0.67,
  "high_severity_violations": 0,
  "critical_violations": 0,
  "structure": {},
  "evidence": [],
  "next_action": "进入人工复审；重点确认语气、细节和本章钩子。",
  "config_version": "v1.1.0"
}
```

## 6. 运行方式

```powershell
# Gate 自测
python build\scripts\anti_ai_review_gate.py --self-test

# 评审指定章节
python build\scripts\anti_ai_review_gate.py --chapters 21-25

# 输出 JSON 结果
python build\scripts\anti_ai_review_gate.py --chapters 21-25 --json

# 直接评审单个文件
python build\scripts\anti_ai_review_gate.py --file build\content\chapters\ch021.nwd --json

# 质量门禁中自动附加 anti_ai_review_gate 字段
python build\scripts\quality_gate_v2.py --chapters 21-25
```

## 7. Web UI 人工审核闭环

默认 Dashboard 现在在章节审核面板中显示 Gate 级别、风险分、自然度分、黄金法则合规率、证据和下一步动作。编辑器提供“提交审核并发布”按钮，但发布前必须：

1. Gate 不能是 `BLOCKED` 或 `GATE_ERROR`；
2. 当前版本先保存为“待审核版”；
3. 人工确认当前 Gate 级别和修改结果；
4. 通过确认后才调用版本发布接口。

发布接口也在后端重复校验，不能只依赖前端按钮。默认后端为 `build/dashboard/dashboard_server.py`，FastAPI 路由同步提供 `/api/chapter/{ch}/review-gate`。

## 7.1 生成前置守卫与批量修复

`build/scripts/chapter_quality_guard.py` 是生成、优化和批量修复共用的前置层：

- 字数不足时只从当前结尾补写有效剧情；超长时先压缩，必要时再进入人工处理；
- 前 500 字检查具体异常、阻力、选择或信息变化，不再只依赖少量固定关键词；
- 对极端重复段落/句子执行窄范围去重，短对白最多保留两次；
- 对已知禁止表达执行有限、可审计替换；复杂语义问题仍交给 LLM 重写或人工复审；
- 每次批量修复先写入 `build/output/repair/backups/`，并在 `build/output/repair/repair_*.json` 保存动作和前后评估。

### 准入合同与人工升级包

`build_admission_contract()` 将风险控制、自然度、句式节奏、人类质感、连载钩子和交付完整性放进生成提示词；它是产出前的准入约束，不是事后评分标签。

当 AI 修复仍未通过时，报告中的 `remediation_plan` 必须回答：AI 下一步具体改什么、最多尝试几轮；哪些问题无法安全靠规则替换解决；人工可选哪种方案及其代价；选择后按什么顺序重新生成、复评和留档。

默认人工方案为：A 局部定向修改；B 先锁定创作意图锚点，再让 AI 重写；C 拆解重排或拆章。人工负责选择修改边界、确认事实/声音锚点和接受代价，不负责凭感觉“通读后通过”。

批量入口：

```powershell
python build\scripts\repair_chapters.py --chapters 1-300 --first-hooks 30
```

Step 1、Step 4 和 Step 6 共用该守卫。Step 6 会在质量报告为 `blocked`、字数不合格或风格门禁失败时拒绝标记 `final`。

## 8. 与主流程的关系

```mermaid
flowchart LR
    A[Step 4 AI 优化稿] --> B[Anti-AI Review Gate]
    B --> C{分级}
    C -->|BLOCKED| D[返工：规则 / 节奏 / 重复]
    C -->|一般| E[人工润色 + 复评]
    C -->|优秀| F[正式人工复审]
    C -->|高级| G[高级人工复审]
    E --> B
    F --> H[一致性 Gate]
    G --> H
H --> I[Step 6 最终定稿]
```

## 9. 人类质感合同与章节长度门槛

Anti-AI Gate 不能靠删除几个模板词来制造“像人”的错觉。粗纲和章节执行上下文现在共享一份 human texture contract：

- 角色必须带着经验、偏见和认知盲区行动；每章至少出现一次犹豫、误判、嘴硬、误会或临场改口，并由行动承担后果；
- 允许短句、停顿、抢话、答非所问和生活惯性等可控不完美，但禁止故意错别字、随机跑题或破坏可读性；
- 流行梗只能作为角色化表达，优先转译成本世界的比喻或黑话，不能堆梗或用梗替代冲突；
- 每章正文按中文字符统计，生成、续写、质量门禁和完成判定统一执行最低 2000 个中文字符。短章最多进行三轮尾部续写，仍不足时只能保留为未完成/待修复状态，不得标记 approved。

这份合同是写作约束，不是关键词命中器；Gate 负责给出证据和复审信号，不能把“出现了一个梗”误当作人类质感达标。

## 10. 更新约定

- 新增或删除 Anti-AI 规则：更新 `anti_ai_review_gate.json`、本文件和 changelog；
- 修改等级阈值：升级 Gate 配置版本，并补充一组回归样本文本；
- 改变 Gate 的阻断条件或输出字段：同步升级 workflow 文档版本；
- 新增外部检测器：作为辅助信号接入，不得覆盖本地证据和人工复审结论；
- 任何“检测通过”都只能解释为“通过当前内部 Gate”，不能写成“保证绕过外部 AI 检测”。

# 梗候选池与剧情触发规则

## Background

网络梗在创作系统中应承担“情绪、语用和叙事功能”，而不是把热搜原句当作可直接粘贴的台词。直接复制会造成时代错位、角色失声、世界观出戏和查重风险；只有把梗抽象为可组合的思路要素，才适合进入粗纲与章节临场模块。

## Decision

`build/dict/meme_bank.json` 使用 `meme-bank-v2 / schema 2.0.0`。候选条目必须同时具备：

- 语义分类与子分类；
- 结构化 `trigger_conditions`，包含触发类型、触发 ID 和说明；
- 玄幻、高武、系统等题材标签；
- 情绪、叙事功能、适用场景和避用场景；
- 转译方式、风险等级、单章使用上限、来源观察时间和状态。

## Current Rule

变体引擎只接收结构化 `meme_context`，可按 `categories`、`subcategories`、`trigger_ids`、`genre_tags` 和 `risk_ceiling` 过滤。关键词命中不是意图识别方案；固定逻辑只负责对 AI 已产出的结构化上下文做安全过滤、去重和限额。

候选状态与正文 canon 分离。`candidate` 只能作为草稿/规划提示中的待选素材，必须经过角色化、世界内转译和章节级审核后，才可能成为正文表达；系统不得自动晋升。

## Character Continuity

梗的连续性不以“同一句话出现几次”判断，而以角色是否持续消费同一语义功能判断。正文或结构化草稿需要显式写入 `meme_usage`：

```json
{
  "character_id": "character_x",
  "meme_id": "meme_self_mockery_failure_0001",
  "surface_mode": "dialogue",
  "transform_mode": "world_slang",
  "observed_by": ["character_y"],
  "evidence": "角色用本世界黑话回避承认失败",
  "status": "candidate"
}
```

同一梗族在不同章节、不同载体或不同转译方式中持续出现，会形成角色级暂定隐性标签：一次是 `incidental`，跨两章是 `emerging`，跨三章或多种载体稳定复现后是 `established`。标签只描述“角色倾向如何处理场面”，不直接保存为网络原句。

连续性审计会提示相邻章节机械复用、六章窗口内过量消费、一个章节消费多个梗族以及缺少角色绑定/正文证据的事件。这些属于局部质量债务，不应自动阻断全书导演链；只有在 AI 确认并经审核后，才允许把隐性标签提升为正式人物纹理。

## Density, Fit and Review Tolerance

梗审核使用三个相互独立的维度：

- `density_policy`：检查章、篇、卷和角色四层消费量。默认单章最多一个梗族；篇、卷使用章节比例和角色十章消费量共同限制堆叠。
- `fit_policy`：只读取结构化字段，按触发条件、角色连续性、题材、分类和转译证据计算 0–1 契合度；不使用原文关键词猜测剧情意图。
- `review_tolerance`：`strict` 适合高潮、悼亡和严肃揭示；`balanced` 是普通章节默认值；`lenient` 适合试写、喜剧缓冲或风格实验。容忍度只改变当前梗审核的处理级别。

戏剧效果是独立于题材分类的正交维度。候选可同时拥有多个效果标签，例如“尴尬 + 喜剧”适合失败后的关系摩擦，“强烈对比 + 情景冲突”适合身份暴露或局部反转。`dramatic_effect.primary` 表示主要消费目的，`effect_tags` 表示可组合的副作用，`intensity` 区分轻、中、强，`recommended_delivery` 指向对白、动作、物件、关系或证据等呈现载体。

效果筛选使用 `meme_context.effect_tags` 或 `meme_context.primary_effect`；契合度报告则增加 `effect_alignment`。这样“网络来源分类正确”不等于“本章戏剧用途正确”，可避免喜剧抢走悼亡场景、尴尬稀释终局宣言或强冲突堆叠造成审美疲劳。

## Character and Setting Associations

`build/dict/meme_bindings.json` 保存两种偏好：

- `character_bindings`：角色偏好的梗族、分类、戏剧效果和避用效果。它描述角色可能如何处理场面，不等于把某个梗写入固定口头禅。
- `setting_bindings`：地点、阵营、职业或制度自带的交易方式、公共话语、身份秩序和世界观反差。它提供场景纹理，不强制角色说出某种表达。

`meme_association.py` 依据结构化字段生成三类结果：绑定推荐、标签相近推荐和相似梗子候选池。相似度来自梗族、分类、子分类、触发条件、戏剧效果、题材和强度等字段；不使用原句相似度或关键词命中替代语义判断。

variation 合同会输出推荐理由和相似候选摘要。推荐和绑定始终标记为 `review_required`，只能作为 AI 草稿和人工选择的候选，不能自动晋升人物 canon 或世界设定 canon。

## Phonetic Naming Pool

谐音梗不与普通台词梗混用，单独存放在 `build/dict/phonetic_pun_bank.json`。它按 `carrier_type` 区分：

- `person_name`：角色本名、代号、称号和内部称呼；
- `place_name`：城邦、街区、基地、设施和荒野地点；
- `event_name`：灾变、任务、实验、计划和行动。

每条记录同时保存 `source_name`、`pun_label`、`relation_type`、`meaning_shift`、`effect_tags` 和实体 `trigger_conditions`。推荐器可以按实体绑定和载体类型返回命名候选；近邻池则优先返回同一实体的别名变体，再返回同一载体、效果或谐音关系的候选。

命名候选的审核重点是“是否仍能识别原实体”和“是否适合当前叙事层级”。正式 canon 名称、角色口头称呼、民间俗称、敌对阵营黑话和事件事后简称应保持层级分离，不能因为候选命中就自动替换正式名称。

审核报告返回 `pass`、`review` 或 `blocked`，并明确 `scope=local_meme_review_only`。即使单个梗被阻断，也只要求替换、转译或人工确认，不得把局部梗问题写入全书 `replan_required`。

## Examples

章节规划可以向变体合同传入：

```json
{
  "meme_context": {
    "categories": ["tech_ai"],
    "trigger_ids": ["record_conflict"],
    "genre_tags": ["系统"],
    "risk_ceiling": "medium"
  }
}
```

返回的候选仍需由 AI 改写为本世界黑话、物件反应、动作或关系仪式，并让另一角色或后果回应，避免成为独立的旁白标签。

## Failure Modes

- 候选只剩标签、没有触发条件：由 `validate_meme_bank.py` 拒绝。
- 触发条件被实现为原文关键词匹配：违反 AI-first 规则，应改为结构化规划字段。
- 候选直接进入正文或 canon：检查 `status` 与章节审核边界。
- 梗破坏时代、题材或高潮语气：通过 `genre_tags`、`risk_ceiling` 和 `avoid_contexts` 降级或过滤。

## Related Modules

- `build/dict/meme_bank.json`
- `build/scripts/generate_meme_bank.py`
- `build/scripts/validate_meme_bank.py`
- `build/scripts/story_variation_engine.py`
- `build/scripts/meme_continuity.py`
- `build/scripts/meme_review.py`
- `build/scripts/test_meme_bank.py`
- `build/scripts/test_meme_continuity.py`
- `build/scripts/test_meme_review.py`
- `build/dict/meme_bindings.json`
- `build/scripts/meme_association.py`
- `build/scripts/test_meme_association.py`
- `build/dict/phonetic_pun_bank.json`

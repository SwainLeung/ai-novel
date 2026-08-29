# 实体命名注册表与统一性规则

## Background

小说中的名称不仅是字符串，还承担身份、视角、阵营和叙事阶段。主角可能同时拥有本名、代号和实验编号；阵营可能拥有正式名称、民间俗称和敌对黑话；事件也可能拥有官方标题和事后简称。如果没有统一注册表，正文容易出现同名冲突、称呼越权、反转提前泄露或注销名称重新被误用。

## Decision

`build/dict/name_registry.json` 以稳定 `entity_id` 管理主角、配角、阵营、势力、地点和事件。名称层级包括：

- `canonical`：当前正式名称，每个活动实体只能有一个；
- `codename`：任务、黑市或组织内部代号；
- `title`：职位、称号或实验编号；
- `alias`：活动别名；
- `slang`：民间、敌对阵营或特定关系中的称呼；
- `phonetic_candidate`：谐音或近音候选，不代表已采用。

## Current Rule

名称生成使用 `build_name_generation_contract` 输出 AI 请求结构和候选验收结构。AI 负责创造名称及解释读音、语义、时代、阵营和歧义；固定代码只负责字段校验、归一化、冲突检测、注册、注销和审计。

`register_name` 与 `register_entity` 只返回新的注册表副本，不隐式写回文件。正式名、代号、俗称和候选名必须通过审核决定是否进入正文上下文。`retire_name` 是软注销，保留旧名称、注销原因、时间和替换名称；正式名注销必须提供同实体的正式替换名。

## Consistency Checks

- 活动实体只能有一个活动正式名；
- 活动名称在不同实体之间不得冲突；
- 注销名称不能重新被普通生成器当作活动名称；
- 候选名与正式名、代号分离显示；
- 人名、阵营名、势力名、地点名和事件名使用同一套稳定 ID 与审计规则。

## Related Modules

- `build/dict/name_registry.json`
- `build/dict/phonetic_pun_bank.json`
- `build/scripts/name_registry.py`
- `build/scripts/entity_outline_contract.py`
- `build/scripts/test_name_registry.py`

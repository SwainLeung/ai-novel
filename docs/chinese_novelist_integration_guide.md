# 集成指南：chinese-novelist-skill 特性融合本指南说明如何将 chinese-novelist-skill 的优秀实践整合进现有 AI 小说创作系统（D:\AI novel）。

## 一、偏好记忆系统 → build/memory/preferences/

**整合方式：**
1. `build/scripts/preference_manager.py` - 提供跨会话学习用户偏好的核心类
2. `build/memory/preferences/user-preferences.json` - 存储偏好数据的标准格式
3. 在 NovelForge 的 Phase 0（初始化）加载偏好，并用于：
   - 选项排序（ favoriteGenres 中的题材优先显示）
   - 个性化欢迎语（"欢迎回来！基于你的习惯..."）
   - 中断续写检测（读取 02-写作计划.json 寻找 in_progress 状态）

## 二、三层递进式问答 → NovelForge/prompts/phase1-*.md

**整合方式：**
1. Phase 1 Layer 1（核心定位，Q1-Q3）→ `prompts/layer1-core.md`
2. Phase 1 Layer 2（深度定制，Q4-Q8）→ `prompts/layer2-customize.md`  
3. Phase 1 Layer 3（标题生成）→ `prompts/layer3-title.md`

每个阶段的提示词模板应遵循原有的 AskUserQuestion 交互模式，但结构更清晰，支持随机生成和跳过。

## 三、黄金法则验证 → build/rules/golden_rules.py

**整合方式：**
1. 在 ConsistencyService 中增加 GoldenRulesValidator 调用
2. 每章创作后自动执行三条法则的检查
3. Violations 纳入质量评分体系（与 constitution 检查并列）

## 四、悬念技巧库 → build/rules/suspense_techniques_ref.md

**整合方式：**
1. 在 ChapterBlueprint plan-template.json 中添加 `chapter_hook_type` 和 `opening_hook_type` 字段
2. nwd_conversion.py 读写这些字段时保持兼容性
3. 在创作阶段指导作者为每章选择钩子类型（十三式选其一）和引子类型（七式选其一）

## 五、字数检查升级 → build/scripts/chapter_wordcount_checker.py

**整合方式：**
1. 替代原有简单的字数检查脚本（如有）
2. Phase 3 创作流程中每章完成后自动调用
3. Phase 4 自动校验阶段批量运行 --all 模式
4. 低于阈值的章节触发 content-expansion 自动扩充流程

## 六、写作模式选择 → NovelForge/workflow/pattern-selection.md

三种写作模式支持：
- **串行**（serial）：主 Agent 逐章写，稳定可靠
- **子Agent并行**（subagent-parallel）：分批派生子 Agent，追求速度
- **Agent Teams**（team-based）：多 Agent 协作，需手动开启

这些模式直接对应 write_mode 字段写入 02-写作计划.json，并在 Phase 3 启动时根据该字段分发工作。

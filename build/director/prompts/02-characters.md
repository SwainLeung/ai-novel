# Director Step 2: 角色全谱系生成

## 输入
来自 Step 1 的 framing 结果。

## 任务
为 2000 章小说设计完整的角色谱系。

## 输出格式
```json
{
  "protagonist": {
    "name": "主角名",
    "age_start": 16,
    "origin": "穿越前身份",
    "personality": ["核心性格"],
    "golden_finger": {
      "name": "金手指名称",
      "type": "金手指类型",
      "origin": "来源",
      "core_ability": "核心能力",
      "rules": ["运作规则"],
      "progression": {"early": "早期能力", "mid": "中期能力", "late": "后期能力"}
    },
    "appearance": "外貌描述",
    "background": "背景",
    "goal": "终极目标",
    "motivation": "动机",
    "flaw": "性格缺陷",
    "starting_abilities": ["初始能力"],
    "character_arc": {
      "ch1": {"emotion": "初始情绪", "confidence": 1},
      "ch500": {"emotion": "中期情绪", "confidence": 5},
      "ch1000": {"emotion": "后期情绪", "confidence": 8},
      "ch2000": {"emotion": "终局情绪", "confidence": 10}
    }
  },
  "main_characters": {
    "allies": [{"name": "", "role": "", "personality": [], "power_range": "", "arc_summary": "", "chapter_range_visible": [1, 500]}],
    "antagonists": [{"name": "", "role": "", "personality": [], "power_range": "", "arc_summary": "", "chapter_range_visible": [1, 500]}],
    "mentors": [{"name": "", "role": "", "personality": [], "power_range": "", "chapter_range_visible": [1, 500]}],
    "neutrals": [{"name": "", "role": "", "personality": [], "power_range": "", "chapter_range_visible": [1, 500]}]
  },
  "relationship_graph": {
    "protagonist→name": "关系类型"
  },
  "key_principles": ["角色一致性的核心原则"]
}
```

## 约束
- main_characters 总共 15-25 个
- 每个角色必须有 chapter_range_visible（出场章节范围）
- 角色名必须独特，不重复
- 角色能力必须符合 power_system 框架

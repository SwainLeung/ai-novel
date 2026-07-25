# Director Step 1: 书级框架设定 (Framing)

## 任务
为一部 2000 章网络小说确定顶层框架。

## 输入风格定义
- 平台：番茄小说
- 题材：东方玄幻 / 苟道流 / 长生流 / 穿越
- 风格：稳中求进、低调发育、扮猪吃虎、慢节奏长线叙事
- 用户偏好：无CP、非后宫、偏理性向

## 输出格式（严格 JSON）
```json
{
  "_meta": {
    "project": "项目名称",
    "genre": "题材标签",
    "target_platform": "番茄小说",
    "total_chapters": 2000,
    "version": "1.0"
  },
  "framing": {
    "logline": "一句话概括（30字内）",
    "theme": "核心主题",
    "tone": "叙述基调",
    "unique_selling_point": "区别于其他苟道流的独特卖点"
  },
  "stage_groups": [
    {
      "stage": "篇名",
      "stage_number": 1,
      "chapter_range": [1, 500],
      "power_span": "起始修为 → 终结修为",
      "core_conflict": "该篇核心冲突",
      "emotional_arc": "情感曲线描述"
    }
  ],
  "power_system": {
    "name": "力量体系名称",
    "levels": [
      {"name": "境界名", "stage_count": "细分阶", "description": "描述", "lifespan_bonus": "寿元加成"}
    ],
    "unique_mechanics": "本小说专属体系特色",
    "rules": ["体系规则"]
  },
  "map_tiers": [
    {"tier": "界域名", "description": "描述", "key_locations": ["关键地点"]}
  ]
}
```

## 约束
- stage_groups 为 4 篇（4个 stage），每篇 500 章
- 每篇 power_span 必须有明确的起点和终点
- map_tiers 至少 3 个层级
- power_system.levels 至少 8 个境界
- 不使用已有 IP 的角色名/地名

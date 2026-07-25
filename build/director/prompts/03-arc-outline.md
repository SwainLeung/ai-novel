# Director Step 3: 4篇×5大章×100小章 三层规划

## 输入
Step 1 的 framing + Step 2 的 characters

## 任务
生成 4 大篇 × 5 大章 × 100 小章的完整三层结构（共 2000 章）。

分两阶段：
1. **20 个大章概要**（4篇×5章）：每章 100 章的范围、核心冲突、关键桥段
2. **第一卷逐章细纲**（ch1-100）：每章 scenes/characters/钩子
3. **其余 1900 章**：每 100 章为一个 block，每 block 以 10 章为粒度提供概括

## 输出格式
```json
{
  "arcs": [
    {
      "arc_number": 1, "title": "第一篇名",
      "stages": [
        {
          "stage_number": 1,
          "title": "第一大章名",
          "chapter_range": [1, 100],
          "power_span": "起始→终点",
          "location": "主要场景",
          "main_conflict": "核心冲突",
          "key_tropes": ["关键桥段"],
          "climax_chapter": 98,
          "arc_emotion": {"start": "起始情绪", "end": "终末情绪"},
          "detailed_chapters": [
            {
              "ch": 1,
              "title_suggestion": "章名",
              "plot_type": "开场/发展/冲突/高潮/过渡",
              "word_target": "2500-3000",
              "tension_target": 5,
              "scenes": [
                {"scene": 1, "type": "场景类型", "content_hint": "内容提示", "word_estimate": 800}
              ],
              "required_characters": ["角色"],
              "required_locations": ["地点"],
              "foreshadowing_to_plant": [],
              "hooks_for_next": "章末钩子"
            }
          ],
          "block_summaries": [
            {
              "block": "ch1-10",
              "summary": "总体情节概括",
              "key_events": ["关键事件"],
              "character_appearances": {"角色名": "出场说明"}
            }
          ]
        }
      ]
    }
  ],
  "tension_curve": {
    "per_chapter": [5, 4, 6, ...],
    "description": "张力曲线说明"
  }
}
```

## 约束
- stage_number 1-5 为第一篇，6-10 为第二篇，依此类推，共 20 个
- detailed_chapters 只生成第 1 卷（ch1-100），共 100 条
- 其余 1900 章用 block_summaries 覆盖，每 10 章一个 block
- 每章 tension_target 在 1-10 之间
- 第 1 章必须有强力钩子
- 每 100 章的结尾（第 100/200/300...章）必须有篇级高潮
- 每 500 章的结尾（第 500/1000/1500/2000章）必须有书级大高潮
- 张力曲线建议：低(1-3)→中(4-6)→高(7-8)→爆发(9-10)→回落(4-6)
- 所有 required_characters 必须在 Step 2 的角色谱系中
- 输出必须包含完整 100 条的 detailed_chapters 数组

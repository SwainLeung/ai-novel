# Director Step 5: Memory Bank 骨架初始化

## 输入
Steps 1-4 的全部输出

## 任务
生成可运行的 memory_bank.json 初始骨架，供 `update_from_chapter.py` 使用。

## 输出格式
```json
{
  "version": "1.0",
  "last_updated": null,
  "characters": {
    "主角名": {
      "current_level": "初始境界",
      "current_sub_stage": "细分阶",
      "inventory": [],
      "relationships": {},
      "known_secrets": [],
      "current_location": "初始地点",
      "qi_base": 100,
      "lifespan_points": 0,
      "accumulated_lifespan": 0,
      "abilities_unlocked": ["初始能力"],
      "last_seen_chapter": 0
    }
  },
  "world_state": {
    "faction_power": {},
    "significant_events": [],
    "global_timeline": []
  },
  "foreshadowing_pending": [],
  "plot_thread_status": {}
}
```

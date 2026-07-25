# Director Step 4: 线索网络生成

## 输入
Steps 1-3 的输出

## 任务
设计贯穿 2000 章的全部主要线索、支线伏笔和回收计划。

## 输出格式
```json
{
  "threads": [
    {
      "id": "thread_001",
      "name": "线索名称",
      "type": "main/side/mystery/romance/world",
      "importance": 1-10,
      "status": "open",
      "first_hint_chapter": 5,
      "development_chapters": [50, 120, 300],
      "revelation_chapter": 1500,
      "closure_chapter": 1800,
      "characters_involved": ["角色"],
      "description": "线索详情",
      "expected_twist": "预期反转"
    }
  ],
  "foreshadowing_checks": [
    {"item": "伏笔项", "planted_chapter": 10, "expected_pickup": 200, "status": "pending"}
  ]
}
```

## 约束
- 至少 5 条主线 threads，至少 10 条支线 threads
- 每条 thread 必须包含 first_hint_chapter 和 closure_chapter
- 前 10 章必须埋下至少 3 个伏笔
- 间隔超过 500 章的伏笔需要中间有 development_chapters 提醒

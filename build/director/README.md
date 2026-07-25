# Director Agent — AI 统筹规划管线

## 管线顺序
```
Step 1: 01-framing.md       → 书级框架 + 世界观顶层设计
Step 2: 02-characters.md     → 角色全谱系
Step 3: 03-arc-outline.md    → 4篇×5大章×100小章 完整规划
Step 4: 04-plot-threads.md   → 线索网络
Step 5: 05-memory-bank.md    → Memory Bank 骨架
```

## 输出目录
`build/director/output/` — 每步的输出文件

## 最终产物
- `build/dict/world.json`（世界观）
- `build/dict/characters.json`（角色全谱系）
- `build/pages/arc-outline.json`（4篇×5大章三层规划）
- `build/pages/chapter-plans/`（100小章逐章细纲）
- `build/pages/plot-threads.json`（线索网络）
- `build/workspace/memory_bank.json`（记忆骨架）

## 约束
- 不修改 NovelForge 或 novelWriter 上游代码
- 所有输出为 JSON，与现有脚本管线兼容
- 支持 checkpoint：每步可中断后从中断处续跑

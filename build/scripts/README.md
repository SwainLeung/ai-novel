# AI 写作管线 — 使用说明 v3.0 (2000章架构)

## 2000章完整架构

本项目规划为67卷、2000章的超长篇玄幻修真小说。

### 四大舞台阶段

| 阶段 | 卷数 | 章节 | 字数 | 核心冲突 | 力量体系 |
|------|------|------|------|---------|---------|
| 凡间篇 | Vol.1-25 | Ch.1-740 | ~185万字 | 穿越→飞升 | 炼气→大乘 |
| 神界篇 | Vol.26-45 | Ch.741-1340 | ~150万字 | 神界底层→超脱 | 神人→超脱境 |
| 超脱篇 | Vol.46-60 | Ch.1341-1800 | ~125万字 | 维度之上→永恒 | 超脱→无量境 |
| 终章篇 | Vol.61-67 | Ch.1801-2000 | ~50万字 | 回顾→长生永恒 | 永恒 |

### 长生录六阶段

| 阶段 | 章节范围 | 核心能力 | 对应卷数 |
|------|---------|---------|---------|
| Phase 1 | Ch.1-100 | 寿元积累 | Vol.1-4 |
| Phase 2 | Ch.101-300 | 寿元转化 | Vol.4-10 |
| Phase 3 | Ch.301-600 | 法则感知 | Vol.11-20 |
| Phase 4 | Ch.601-1000 | 时空穿梭 | Vol.21-34 |
| Phase 5 | Ch.1001-1500 | 因果律 | Vol.34-50 |
| Phase 6 | Ch.1501-2000 | 永恒 | Vol.51-67 |

### 每卷标准结构 (30章/卷)

```
Ch.N-N+10:  新地图适应 / 铺垫 (10章)
Ch.N+11-N+20: 暗中发展 / 积累 (10章)
Ch.N+21-N+25: 机缘 / 突破 (5章)
Ch.N+26-N+30: 大事件高潮 / 钩子 (5章)
```

### 节奏控制

- 每10章一个小高潮
- 每30章一个大高潮（卷末）
- 每次大事件后必有1-2章平静期用于修炼
- 每2-3卷提升一个大境界
- 每5-8卷更换主要舞台

## 数据文件

### 核心架构
- `build/pages/volume-outline.json` — 67卷完整大纲
- `build/pages/macro-architecture.json` — 宏架构详细数据
- `build/dict/characters.json` — 角色档案
- `build/dict/world.json` — 世界观/力量体系

### 工作空间
- `build/workspace/memory_bank.json` — 全书记忆库
- `build/workspace/arc_matrix.json` — 人物弧线矩阵
- `build/workspace/tension_map.json` — 张力曲线目标

### 脚本
- `build/scripts/generate_chapter.py` — 章节生成 (含字数校验)
- `build/scripts/quality_gate.py` — 质量门禁 (导出前必跑)
- `build/scripts/export_pipeline.py` — 多格式导出
- `build/scripts/quality_assess.py` — 质量评估
- `build/scripts/check_consistency.py` — 一致性检查
- `build/scripts/generate_macro_architecture.py` — 宏架构生成器

## 质量标准 (MANDATORY)

每章必须满足:
- 字数 ≥2000 (含标点)
- 字数 ≤5000
- 目标 2500字/章
- 必需 Section: Title, ChapterMeta, Body
- 标题格式: 第N章 XXX

## 完整管线流程

### Phase 1: 数据准备
```bash
python build/scripts/generate_chapter.py <章号>
```

### Phase 2: AI 生成正文
在 `[Body]` section中填充正文，严格遵循≥2000字。

### Phase 3: 质量门禁 (必跑)
```bash
python build/scripts/quality_gate.py
# 退出码: 0=全部通过, 1=有失败项
```

### Phase 4: 导出
```bash
python build/scripts/export_pipeline.py html
python build/scripts/export_pipeline.py txt
python build/scripts/export_pipeline.py all
```

## 输出位置

| 产物 | 路径 |
|------|------|
| 章节源文件 | `build/content/chapters/chNNN.nwd` |
| HTML导出 | `build/output/exports/html/index.html` |
| TXT导出 | `build/output/exports/txt/` |
| 质量报告 | `build/output/stats/quality_report.json` |
| 宏架构 | `build/pages/macro-architecture.json` |

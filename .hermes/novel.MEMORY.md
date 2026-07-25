# novel.MEMORY.md — 网络小说创作管线事实存储

## 项目信息
- 根目录: D:\AI novel
- 平台: 番茄小说 / 起点中文网 / 七猫 / 纵横
- 当前状态: 正文生成完成，质量优化中

## 小说信息
- 书名: **《苟在异界长生久视》**（又名 长生纪）
- 主角: 陈默（陈长生）— 历史系研究生穿越
- 金手指: 长生录/岁月沉淀面板（将时间转化为修为熟练度）
- 题材: 修仙·苟道流·长生流
- 总规划: **2000章 · 67卷**
- 状态: 全本 draft 草稿，待终审优化

## 目录结构
```
D:\AI novel\
├── README.md              # 技术入口
├── novel.SOUL.md          # 创作灵魂
├── .hermes\
│   └── novel.MEMORY.md    # ← 本文件
├── NovelForge\            # 卡片式创作引擎 (FastAPI + Electron)
├── novelWriter\           # 结构化写作工具 (Python + PyQt6)
├── build\                 # ★ 核心工作目录
│   ├── content\chapters\  # 1997章正文 (ch004-ch2000, .nwd格式)
│   │   └── _backup\       # ch001-ch003 备份
│   ├── pages\             # 卷纲/细纲 (67卷完整规划)
│   ├── dict\              # 世界观/角色设定
│   ├── output\            # 导出产物 (HTML/DOCX/EPUB/TXT + stats)
│   ├── scripts\           # 25+ 管线脚本
│   ├── director\          # AI统筹管线
│   ├── dashboard\         # Web仪表盘
│   ├── canon\             # 一致性档案 (角色/事件/地点)
│   ├── memory\            # 三层记忆系统
│   │   ├── longterm\      # 长期记忆 (世界观/力量体系/剧情设计)
│   │   ├── midterm\       # 中期记忆 (各篇状态)
│   │   └── shortterm\     # 短期记忆 (当前章上下文)
│   ├── workspace\         # 运行态 (arc_matrix/memory_bank/tension_map)
│   └── templates\         # HTML模板
├── docs\                  # 分篇文档
│   ├── arcs\arc-{1..4}\   # 4篇 README + notes
│   └── system\            # 系统技术文档
├── code\                  # 发布/工具脚本 (空)
└── reference\             # 参考资料 (空)
```

## 管线状态
- 初始化: 2026-06-21
- 正文生成完成: 2026-06-21 (ch004-ch2000, 1997章)
- 最新优化: 2026-06-25（前100章全量重写完成）
- 最新章节: ch100「碎片的秘密」
- 优化完成: ch001-100（新设定：纪元天道残魂·长生录）
- 规划完成: ch001-100（完整细纲，每5章一个弄拙成巧反转）
- 待优化: ch101-2000（原批量生成稿）
- 当前进度: 100章节已优化 / 2000章总规划

## 内容质量
- 质量检测覆盖: ch001-ch999 (Score 77-87，满分100)
- 主要问题:
  - 对话占比极低 (0-1.4%，SOUL要求40-60%)
  - 缺少章末钩子 (WARNING: missing_hook)
  - 部分章节内容重复 (批量生成痕迹)
- ch1000-2000: 未进行质量检测
- ch2000: 结尾含"(扩展结束)"标记，非正式终章

## 导出产物
- HTML: `苟在异界长生久视.html` + `苟在异界长生久视_全2000章.html`
- DOCX: `exports/docx/未命名小说.docx`
- EPUB: `exports/epub/未命名小说.epub`
- TXT: `exports/txt/未命名小说_全文.txt`
- 导出统计: 过时（只统计了前5章）

## 关键配置
- 单章字数目标: 2000-4000
- 当前每章实际: ~2000字
- 更新频率: 日更4000-8000字 (规划)
- 平台首发: 待定

## 子工具引用
### NovelForge
- 路径: D:\AI novel\NovelForge\
- 用途: 卡片式创作引擎（未正式接入管线）

### novelWriter
- 路径: D:\AI novel\novelWriter\
- 用途: 结构化写作工具（.nwd格式兼容，导出管线参考）

## 后端升级完成（2026-06-24）
http.server → FastAPI 迁移完成 ✅

### 新架构
```
build/dashboard/
├── server.py          ← FastAPI 主入口（uvicorn运行）
├── noveldb.py         ← 数据层（不变）
├── schemas.py         ← Pydantic 数据模型（新增）
├── api/
│   ├── chapters.py    ← 章节 CRUD + 审核 + 冲动检测
│   ├── dashboard.py   ← 进度统计 + 质量摘要
│   ├── world.py       ← 世界观/角色
│   └── threads.py     ← 剧情线
└── index.html         ← 前端（不变）
```

### 验证状态
- ✅ `/api/dashboard` → 进度面板数据
- ✅ `/api/tree` → 章节目录树
- ✅ `/api/chapter/{ch}/full` → 章节完整内容
- ✅ `/api/chapter/{ch}/review` → 全维度审核
- ✅ `/api/chapter/{ch}/impulse` → 冲动检测
- ✅ `/api/chapter/{ch}/save` → 保存章节
- ✅ `/api/world` → 世界观
- ✅ `/api/threads` → 剧情线
- ✅ **Swagger 文档** → http://127.0.0.1:8765/docs
- ✅ 前端 `index.html` 兼容

### 优势
- 自动 API 文档（不再需要手查路由）
- Pydantic 数据校验（请求/响应验证）
- 结构化路由（模块化拆分）
- 后续可无缝对接 PostgreSQL
### 旧计划（已执行）
```
build/dashboard/
├── noveldb.py          ← 已有（数据层，保留不改）
├── server.py           ← 新建 FastAPI 主入口
├── api/
│   ├── chapters.py     ← 章节 CRUD + 审核
│   ├── world.py        ← 世界观/角色
│   ├── dashboard.py    ← 进度统计
│   └── threads.py      ← 剧情线
├── schemas.py          ← Pydantic 数据模型
├── requirements.txt    ← fastapi + uvicorn
└── index.html          ← 前端保留（兼容）
```

### 核心风格确立（2026-06-25）
- **不杀人但诛心**：主角从不出手杀人，解决方案=跑路/借刀/布局/诛心
- **时间跳跃**：每50章跳一次时间，形成物是人非的叙事循环
- **无厘头弄拙成巧**：主角的成功都是因为搞砸了某件事，而搞砸的方式恰好解决了问题
- **反韩立**：不是谨慎战斗型，是逃跑大师/生存艺术家

### 当前完成状态
- ✅ ch001-030 反转版重写完成（弄拙成巧 ×6个反转块）
- ✅ 世界观风格确立（不杀人·诛心·时间跳跃·弄拙成巧）
- ✅ 写作规范更新（SKILL.md 同步）
- ✅ Dashboard 标题更新

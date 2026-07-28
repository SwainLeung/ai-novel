# 网络小说创作管线 Skill

AI 辅助长篇网络小说（苟道流/长生流）的完整创作体系，含数据模型、质量审核、AI 特征控制、Dashboard 管理。

## 适用场景

- 创作长篇网络小说（2000章级），尤其是穿越/修仙/苟道流题材
- 需要统一管理世界观/角色/章节/伏笔的数据管线
- 需要对章节质量进行多维度审核（爽点/钩子/节奏/AI特征）
- 需要降低 AI 生成文本的可检测性

## 核心架构

### 目录结构
```
project/
├── build/
│   ├── dashboard/          # Web 工作台
│   │   ├── server.py       # FastAPI 后端
│   │   ├── noveldb.py      # 统一数据模型
│   │   ├── schemas.py      # Pydantic 请求/响应 Schema
│   │   ├── api/            # 按模块拆分的 API 路由
│   │   │   ├── chapters.py # 章节 CRUD + 审核 + 冲动检测
│   │   │   ├── dashboard.py# 进度统计 + 质量摘要
│   │   │   ├── world.py    # 世界观/角色
│   │   │   └── threads.py  # 剧情线/伏笔（含拼图进度）
│   │   └── index.html      # 单页前端
│   ├── content/chapters/   # 正文 .nwd 文件
│   ├── dict/               # 世界观 + 角色 JSON
│   ├── pages/              # 规划（卷纲/细纲/剧情线）
│   ├── scripts/            # 管线脚本
│   │   ├── deepseek_style_integration.py # ★ 风格检测引擎
│   │   └── quality_gate_v2.py            # 已集成风格检测
│   └── output/             # 导出产物 + 质量统计
├── docs/
│   ├── arcs/               # 分篇文档
│   ├── changelog/          # 变更记录
│   └── system/             # 系统架构文档
└── novel.SOUL.md           # 创作灵魂（写作规范）
```

### 数据模型 (NovelDB)

所有 JSON 文件通过 `noveldb.py` 统一管理，不直接读写文件：

```python
db = NovelDB()
db.get_chapter(1)          # → 解析 .nwd 文件
db.save_chapter(1, content)# → 自动版本快照
db.review_chapter(1)       # → 全维度审核
db.build_dashboard()       # → Dashboard 聚合数据
db.get_world()             # → world.json + framing.json 合并
```

### 后端 (FastAPI)

替代 http.server，路由按模块拆分：

```python
# server.py 主入口
app.include_router(chapters_router)  # 章节 CRUD
app.include_router(dashboard_router) # 进度统计
app.include_router(world_router)     # 世界观
app.include_router(threads_router)   # 剧情线
```

自动生成 Swagger 文档在 `/docs`。

## 写作规范

### 核心原则
- **网感第一**：黄金三章、每章≥1个爽点、章末钩子
- **人设先行**：主角有清晰目标、配角有记忆点、反派有动机
- **世界观自洽**：力量体系有明确等级、每级有具体描述
- **苟道流慢热**：力量增长慢（100章才到炼气一层）、靠时间积累

### 口吻规则
| 应该写 | 不应该写 |
|--------|---------|
| 对话占比 15-60% | 纯说明式设定堆砌 |
| 战斗用短句动词密集 | 上帝视角全知叙述 |
| 日常用细节描写心理活动 | 超过3段的连续纯对话 |
| 用动作写情绪（攥紧玉简指节发白） | 抽象情绪形容词（他感到很悲伤） |

### 核心风格（2026-06-25 更新）
- **不杀人但诛心**：主角从不出手杀人。冲突方案=跑路/借刀/布局/让人自己作死
- **时间跳跃**：每50章跳一次时间（靠岁月面板），形成物是人非的叙事感
- **无厘头弄拙成巧**：主角的成功都是因为搞砸了某件事，而搞砸的方式恰好解决了问题
- **反韩立**：韩立是谨慎但该出手就出手。我们的主角是逃跑大师/生存艺术家

### 金手指：纪元天道残魂·长生录（2026-06-25 最终版）
本质：**苟道 vs 天道的拉锯战**。系统（天道）鼓励主角冒险获取数据，主角偏不。结果阴差阳错获得机遇，看似天道之子——实则是一号实验体。

#### 核心设定
系统不是工具——它是**上一个纪元的天道残魂**。名叫「长生录」，实为纪元毁灭时仅存的一缕天道碎片。

```
残魂：『去后山，有道规则裂隙，我要采集数据。』
主角：『不去，有妖兽。』
残魂：『本座当年一念可灭万界，你现在连只妖兽都怕？』
主角：『上一纪元的天道被妖兽咬死了？』
残魂：『…放肆！』
主角：『不去。』
残魂：『那你去后山脚下——裂隙余波也能采到一点。』
主角：『不去。』
残魂：『你到底想怎样？！』
主角：『活着。』
残魂：『…………本座怎么会选了你当宿主。』
```

#### 残魂的个性
古老、傲慢、毒舌。看不起这个纪元的天道（『比上一届差远了』）。和主角的关系是互相嫌弃又离不开对方——像一对老夫老妻。

#### 全书最大反转（ch1801-2000）
系统就是最终Boss。残魂收集数据不是为了帮助主角——它是要**重铸自己，取代本纪元天道**。主角要亲手毁掉这个陪伴了2000章的金手指。这是全书最大的情感刀。

#### 写作注意事项
- 残魂要有人格：毒舌、傲慢、偶尔沧桑。不要让系统像机器
- 残魂和主角的斗嘴是日常喜剧来源
- 残魂偶尔会流露出不属于这个纪元的古老知识——埋伏笔
- 残魂帮主角的原因是『他死了我也完了』，不是好心
- 中期残魂恢复记忆后，语气会从毒舌变得深沉

### 力量控制节奏（前200章，含时间跳跃）
- ch001-050：凡人期，炼气都还没到（线性叙事）
- ch051-100：**十年后**，主角还是炼气，同期天才要么死了要么走了
- ch101-150：**二十年后**，主角终于筑基，当年同门已成枯骨
- ch151-200：**五十年后**，主角金丹——那些天赋比他强的，早没了
- 时间跳跃的爽点：不是主角变强了，而是别人都死了他还活着

## 质量审核体系

### 综合评分
权重：字数(25%) + 对话率(25%) + 钩子(25%) + 爽点(25%)

### 爽点检测（8种）
打脸、升级、获得宝物、身份揭晓、对决高潮、顿悟、复仇、救援/守护

检测关键词：
```python
PLEASURE_PATTERNS = [
    ("face_slapping","打脸",[r'打脸',r'震惊',r'哑口无言',r'目瞪口呆']),
    ("level_up","升级",[r'突破',r'晋升',r'进阶',r'达到.*[层期境]']),
    ("treasure","获得宝物",[r'获得',r'捡到',r'夺取',r'收获']),
    ("reveal","身份揭晓",[r'原来他就是',r'真实身份',r'隐藏实力']),
    ("showdown","对决高潮",[r'决斗',r'对战',r'一战',r'分出']),
    ("insight","顿悟",[r'顿悟',r'明悟',r'恍然大悟',r'终于明白']),
    ("revenge","复仇",[r'报仇',r'雪恨',r'终于等到这一天']),
    ("rescue","救援守护",[r'救下',r'守护',r'保护',r'挡在']),
]
```

### 章末钩子检测（8种）
悬念断裂、信息揭晓、新威胁降临、悬念提问、变化突破、秘密泄露、情感冲击、发现宝藏

检测关键词（末500字）：
```python
HOOK_TYPES = {
    '悬念断裂': ['突然','就在这时','万万没想到'],
    '信息揭晓': ['原来','真相','他终于','这背后竟然'],
    '新威胁': ['危险','一股气息','杀意','危机'],
    '悬念提问': ['接下来怎么办','等待他的是','究竟'],
    '变化突破': ['突破','晋升','觉醒','蜕变'],
    '秘密泄露': ['秘密被','隐藏','不为人知'],
}
```

### 节奏分析
- 段落长度分布（超300字段落警告）
- 张力切换频率（短段<50字 ↔ 长段>150字的交替）
- 对话/叙述比例

## AI 特征控制（基于腾讯朱雀检测）

### 高频扣分项及修改

| 问题 | 典型表现（会被检测到） | 修改方法（降低特征） |
|------|----------------------|-------------------|
| 语言模式化 | "他试图…但…"、"映入眼帘的是…"、"仿佛…一般" | 短句+动作+感官细节，删掉"试图""仿佛" |
| 结构高度规整 | "第一…第二…第三…"枚举、每段等长 | 打散枚举，长短句交替（2句短→1句长→1句短） |
| 情感偏弱 | "抱怨和恐慌都没有意义"（抽象概括） | 写具体身体感受（胃里翻腾、指尖发凉、心跳擂鼓） |
| 比喻堆砌 | "像灌了铅"、"如同利刃一般"、"仿佛…" | 减少比喻，多用白描 |
| 推理连接词 | "这意味着…"、"也就是说…"、"因此…" | 删掉推理过渡，直接呈现结论 |
| 完美句式 | 主谓宾完整、没有省略、没有倒装 | 适当口语化：省略主语、插入语气词（嘛/呗/啊） |

### 目标指标
- AI 特征占比控制在 **30%以下**
- 疑似 AI 占比控制在 **15%以下**
- 检测工具：腾讯朱雀 AI 文本检测

### 快速去 AI 味清单（每章可用）
```
□ 检查破折号（——），全部替换为句号/逗号/冒号
□ 删掉"试图"、"仿佛"、"如同"、"映入眼帘"
□ 删掉"第一…第二…第三…"枚举结构
□ 把一句抽象概括改成具体动作+感官
□ 检查是否有连续3段长度相近的段落
□ 加入1-2处口语化表达（嗐/得嘞/好家伙）
□ 删掉"这意味着"、"也就是说"等推理过渡
```

### 引用: humanizer (github.com/blader/humanizer) 核心规则

| # | 规则 | 说明 |
|---|------|------|
| 1 | **破折号清零** | em dash（—）是 AI 最可靠的标志，全部替换为句号/逗号/冒号 |
| 2 | **破三件事** | "第一/第二/第三"、"不仅/而且/还"、三个平行例子 → 打散或删掉一个 |
| 3 | **否定平行** | "不是A，而是B"、"不是靠X，而是靠Y" → 改成肯定句式 |
| 4 | **AI 词汇替换** | 然而→可、从而→就、进而→再、彰显→看出、体现→表明、某种程度上→算是 |
| 5 | **同义词强迫症** | AI 怕重复所以换词，人类会重复同一个词 → 别怕重复 |
| 6 | **虚假范围** | "从X到Y" —— X和Y不在同一维度 → 分开说 |
| 7 | **填充短语** | "值得注意的是"、"不可否认的是"、"众所周知" → 全部删除 |
| 8 | **过度象征** | "这盏灯象征着他的希望" → 删掉象征解读，让读者自己品 |
| 9 | **破折号硬约束** | 最终文本中不允许有 em dash（—）或 en dash（–），发现一个重写一轮 |
| 10 | **信息密度均匀** | 每句都有内容 = AI 特征 → 加入 1-2 句废话/重复/无关观察 |

## AI-Nova 集成组件 (已吸收 — 含 DeepSeek API 风格检测)

从 GitHub repo `AI-Novel-Writing-Assistant` 抽取的质量控制、风格引擎组件与 11 条 Anti-AI 规则已全部集成。

### 目录结构
```
skills/novel-writing-pipeline/
├── ai_nova_integration/
│   ├── __init__.py              # 整合桥接模块 (QualityIntegrationBridge)
│   ├── quality-audit/
│   │   ├── models.py            # Pydantic 质量审核模型
│   │   └── utils.py             # 转换工具函数
│   ├── style-engine/
│   │   └── models.py            # Style Detection 模型
│   └── director-runtime/        # (待扩展)
└── SKILL.md

build/scripts/
├── deepseek_style_integration.py # ★ 新增: DeepSeek API + Anti-AI 风格检测引擎
└── quality_gate_v2.py            # 已自动集成风格检测步骤
```

### Pipeline 集成（DeepSeek API + dry_run 本地检查）

`build/scripts/deepseek_style_integration.py` 是核心风格检测引擎，包含：

- **11 条 Anti-AI 规则**（从 `defaults.ts` 提取）：4 forbidden + 4 risk + 3 encourage
- **20 个高频模板词**：仿佛、似乎、命运、真相、不可名状等
- **`run_style_detection_llm(body)`**：调用 DeepSeek API（需要 `DEEPSEEK_API_KEY`）
- **`dry_run_style_check(body)`**：本地 regex + 统计模式，无需 API

`quality_gate_v2.py` 已自动集成：`process_chapter_with_quality()` 中内置风格检测步骤，有 API Key 自动调用 DeepSeek，否则走 dry_run。

```python
from deepseek_style_integration import run_style_detection_llm, dry_run_style_check

# 有 API Key 则调 DeepSeek，否则本地检查
payload = run_style_detection_llm(body) if os.getenv("DEEPSEEK_API_KEY") else dry_run_style_check(body)

# 遍历检测结果
for v in payload.violations:
    print(f"[{v.ruleType}] {v.ruleName}: {v.reason}")
```

### 桥接模块

```python
from skills.novel_writing_pipeline.ai_nova_integration import QualityIntegrationBridge
from skills.novel_writing_pipeline.ai_nova_integration.quality_audit.models import ReviewIssue

bridge = QualityIntegrationBridge()
# 将 AI-Nova 的风格检测结果转换为现有系统的 ReviewIssue 对象
style_issues = bridge.integrate_style_detection(style_payload)
existing_issues.extend(style_issues)
```

### 特性对齐
| AI-Nova 特性 | 当前映射方向 | 状态 |
|-------------|-------------|------|
| Style Detection Violation → Review Issue | `integrate_style_detection()` 桥接方法 | ✅ 可用 |
| Anti-AI Rule Catalog (11 条) | `ANTI_AI_RULES` 常量 + `dry_run_style_check()` | ✅ 已实现 |
| DeepSeek API 风格检测 | `run_style_detection_llm()` | ✅ 已实现 |
| dry_run 本地检查 | regex + 统计模式 | ✅ 已实现 |
| 高频模板词检测 (20 词) | `HIGH_FREQ_TEMPLATE_WORDS` | ✅ 已实现 |
| LightAuditOutput 流程 | ⏸️ 待适配 (light_assessment_result 可用) |
| Anti-AI 内部评审 Gate | `anti_ai_review_gate.py`：一般 / 优秀 / 高级 + 阻断/人工复审 | ✅ 已实现 |

## Dashboard 界面规范

### 统计卡片
```
[规划:2000] [已有内容:22/2000 1%] [已定稿:0] [已优化:22] [未同步:20]
```
完成度百分比直接跟在"已有内容"数字后面。

### 编辑器
- 显示状态标签（draft/review/final），点击循环切换
- 发布功能合并到状态标签（点 final 即发布）
- 不单独设"发布" tab

### 伏笔拼图
每条伏笔由多个关键章节节点组成：
- **首** = 首次埋坑
- **·** = 发展阶段
- **揭** = 揭晓
- **终** = 闭环

拼图条显示方式：
```
[■░░░░]  ← 绿色=已到达该节点，灰色=未到达
首 · · 揭 终
```

### 数据统计规则
- `written` = 已优化 + 已定稿（不是文件存在数）
- `optimized` = 有对话(≥8%) + 有章末钩子

## 启动方式

```powershell
cd build/dashboard
python server.py
# 工作台: http://127.0.0.1:8765
# API文档: http://127.0.0.1:8765/docs
```

## 关联文件

- `novel.SOUL.md` — 创作灵魂（写作完整规范）
- `build/dashboard/noveldb.py` — 统一数据模型（448行）
- `build/dashboard/api/chapters.py` — 章节审核引擎（含检测规则）
- `build/pages/plot-threads.json` — 伏笔数据结构定义
- `.hermes/novel.MEMORY.md` — 项目状态记忆
- `docs/changelog/global.md` — 变更历史

# `legacy-current` 已归档（2026-09-02）

旧书《这具身份又死了，完成任务的我依旧在基地重生》已停止创作、审核、生成、Dashboard 启动与发布。

- 正式章节从 `build/content/chapters/` 移入本目录的 `content/chapters/`，只保留历史追溯用途。
- 旧书根 `novel.SOUL.md` 移为 `legacy-novel.SOUL.md`；根入口现只指向活跃项目 `nd260830` 的项目级 SOUL。
- `projects/registry.json` 中的 `legacy-current` 状态为 `archived`；运行时不允许为它准备项目 Dashboard。
- 旧版 `start_dashboard.bat` / `start_dashboard.ps1` 改为启动活跃项目 `nd260830`，避免桌面入口重新打开废弃旧书。
- 归档不删除 Git 历史，也不将旧书内容并入 `nd260830`。任何恢复必须显式建立新项目或人工回滚。

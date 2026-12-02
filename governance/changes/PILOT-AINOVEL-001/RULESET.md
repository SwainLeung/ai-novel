# main 分支保护（Ruleset）

- Ruleset：`main-protection`（id `28563594`）
- 目标：默认分支 `main`
- 规则：必须经 PR、必需检查 `candidate-archive / governance` 通过、禁删除、禁强推
- 绕过角色：无（`current_user_can_bypass = never`）

验证方式：

```powershell
git push origin HEAD:main        # 应被 GitHub 拒绝（GH013）
```

变更流程：分支 → PR → CI 通过 → squash 合并。

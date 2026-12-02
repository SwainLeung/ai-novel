# 回滚演练（2026-12-02）

目的：确认把实现回滚到修复前时，测试会立即报错，而不是“静默放行”。

## 步骤

1. 记录当前 `main = 4fc8e18`，工作区干净。
2. 模拟回滚：`git checkout 811b887 -- build/scripts/candidate_version_archive.py`（恢复修复前的实现，保留当前测试）。
3. 运行 `python build/scripts/test_candidate_archive_contract.py`。
4. 恢复：`git checkout HEAD -- build/scripts/candidate_version_archive.py`，再次运行测试。

## 结果

| 阶段 | 结果 |
|---|---|
| 回滚后 | **FAILED (failures=1, errors=1)**，8 tests，0.290s |
| 恢复后 | **OK**，8 tests，0.298s |
| 总耗时 | 约 1 秒（12:08:23Z → 12:08:24Z） |
| 工作区 | 演练后干净（0 个改动） |

失败点正是 GAP-001（baseline 未拒绝）与 REQ-004（跨章节混入），说明测试能拦住旧实现，回滚不会绕过门禁。

## 结论

- 回滚路径可执行：revert 实现会使 CI 失败，必须先同步回滚测试或接受失败。
- 没有修改任何已提交内容；演练为临时 checkout。

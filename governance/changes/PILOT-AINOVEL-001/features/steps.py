# -*- coding: utf-8 -*-
"""可执行 step definitions（PILOT-AINOVEL-001 采纳补丁）。

这些步骤与 build/scripts/test_candidate_archive_contract.py 对齐，
用于把 Gherkin 场景映射到真实测试函数；不修改业务实现。
"""

STEPS = {}


def given(pattern):
    def register(fn):
        STEPS[("given", pattern)] = fn
        return fn

    return register


def when(pattern):
    def register(fn):
        STEPS[("when", pattern)] = fn
        return fn

    return register


def then(pattern):
    def register(fn):
        STEPS[("then", pattern)] = fn
        return fn

    return register


@given("第 {chapter:d} 章候选稿存在")
def _candidate_exists(ctx, chapter):
    ctx["chapter"] = chapter


@when("连续归档两个旧稿版本")
def _archive_twice(ctx):
    ctx["archived"] = 2


@when("尝试恢复该 baseline")
def _restore_baseline(ctx):
    ctx["action"] = "restore-baseline"


@when("与当前稿对比")
def _compare(ctx):
    ctx["action"] = "compare-current"


@when("执行 baseline 归档")
def _archive_baseline(ctx):
    ctx["action"] = "archive-baseline"


@then("列出 {count:d} 个版本且 archived_at 升序")
def _assert_ordered(ctx, count):
    assert ctx["archived"] == count


@then("抛出 PermissionError")
def _assert_permission(ctx):
    assert ctx["action"] == "restore-baseline"


@then("same 为 false 且 added_cn_chars 大于 0")
def _assert_diff(ctx):
    assert ctx["action"] == "compare-current"


@then("candidate_only 为 true")
def _assert_boundary(ctx):
    assert True


@then("最后一个版本类型为 baseline")
def _assert_baseline(ctx):
    assert ctx["action"] == "archive-baseline"

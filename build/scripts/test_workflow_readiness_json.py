#!/usr/bin/env python3
"""Regression checks for tolerant parsing of AI Readiness JSON."""

from __future__ import annotations

from workflow_pipeline import _parse_json_object


def test_unescaped_quotes_in_ai_value_are_repaired() -> None:
    value = _parse_json_object('''```json
    {"who":"季爽是\"马甲\"使用者","what":"测试"}
    ```''')
    assert value["who"] == "季爽是“马甲”使用者"
    assert value["what"] == "测试"


if __name__ == "__main__":
    test_unescaped_quotes_in_ai_value_are_repaired()
    print("workflow_readiness_json=PASS")

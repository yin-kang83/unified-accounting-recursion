# -*- coding: utf-8 -*-
"""unified_syntax.py 可导入 + 核心递推/残差行为。

回归：此前第 4 行多出一对三引号，把模块 docstring 提前闭合，
后续正文被当成代码解析 → SyntaxError，
整个模块（含 README 快速开始示例）不可用。
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from unified_syntax import classify, layer, residual, run  # noqa: E402


def test_module_is_importable():
    """模块能被解析（此前 SyntaxError）。"""
    assert callable(run)


def test_run_straight_line_depreciation():
    result = run(1.0, [-95.0] * 10, 1000.0)
    assert result["类型"] == "维持型"
    assert result["序列"][-1] == 50.0


def test_run_amortized_cost_is_self_driving():
    result = run(1.03, [-500.0] * 4, 9800.0)
    assert result["类型"] == "自驱动型"
    assert result["序列"] == [9800, 9594, 9381.82, 9163.27, 8938.17]


def test_residual_flags_interrupted_chain():
    result = run(1.0, [-95.0] * 5, 1000.0, resets={3: 400.0})
    verdicts = [item["判断"] for item in residual(result["序列"], 1.0, [-95.0] * 5)]
    assert verdicts == ["无异常", "无异常", "递推链中断", "无异常", "无异常"]


def test_classify_and_layer():
    assert classify(1.0) == "维持型"
    assert classify(1.03) == "自驱动型"
    assert classify(0.5) == "耗散型"
    assert layer(True, True, True) == "句法内部"
    assert layer(True, True, False) == "句法边界"
    assert layer(False, False, False) == "句法外部"

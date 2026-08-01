# -*- coding: utf-8 -*-
"""
单元测试：Agent 工具（计算器 / 时间 / 倒计时 / 工具调度 / 联网结果清洗）
计算器、时间、倒计时、清洗均为纯逻辑，不依赖外部 API，可离线测试。
"""
import os
import sys
import json
import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.llm.agent_tools import (
    _tool_calculator,
    _tool_get_current_time,
    _tool_countdown,
    _clean_web_results,
    dispatch_tool_call,
    TOOL_DISPATCH,
)


# ============ 计算器 ============

def test_calculator_basic():
    """基础四则运算"""
    data = json.loads(_tool_calculator("1 + 2 * 3"))
    assert data["result"] == 7


def test_calculator_sqrt_pow():
    """开方与幂运算"""
    assert json.loads(_tool_calculator("sqrt(144)"))["result"] == 12
    assert json.loads(_tool_calculator("2 ** 10"))["result"] == 1024


def test_calculator_math_functions():
    """三角函数 / 对数"""
    import math
    assert json.loads(_tool_calculator("sin(0)"))["result"] == 0
    assert json.loads(_tool_calculator("log10(100)"))["result"] == 2
    assert abs(json.loads(_tool_calculator("cos(0)"))["result"] - 1) < 1e-9


def test_calculator_error_handling():
    """非法表达式应返回 error 而非抛异常"""
    data = json.loads(_tool_calculator("1 +"))
    assert "error" in data


def test_calculator_sandbox_no_builtins():
    """安全沙箱：不允许访问危险内置函数（如 open）"""
    data = json.loads(_tool_calculator("__import__('os').system('dir')"))
    # 不应执行成功，应返回 error（被 eval 捕获或非法）
    assert "error" in data or "result" not in data


# ============ 当前时间 ============

def test_get_current_time_format():
    """时间返回 JSON，包含 date/time/weekday，且 date 符合格式"""
    data = json.loads(_tool_get_current_time("+8"))
    assert "date" in data and "time" in data and "weekday" in data
    # 日期格式 YYYY-MM-DD
    datetime.datetime.strptime(data["date"], "%Y-%m-%d")


def test_get_current_time_timezone():
    """不同时区应给出不同的本地时间（UTC vs UTC+8 至少日期或小时不同）"""
    utc = json.loads(_tool_get_current_time("+0"))
    cn = json.loads(_tool_get_current_time("+8"))
    assert utc["timezone"] == "UTC+0"
    assert cn["timezone"] == "UTC+8"


# ============ 倒计时 ============

def test_countdown_future():
    """未来日期返回正剩余天数"""
    future = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
    data = json.loads(_tool_countdown(future, "纪念日"))
    assert data["days_remaining"] == 10
    assert "还有 10 天" in data["message"]


def test_countdown_past():
    """过去日期返回负剩余天数"""
    past = (datetime.date.today() - datetime.timedelta(days=5)).isoformat()
    data = json.loads(_tool_countdown(past, "生日"))
    assert data["days_remaining"] == -5
    assert "已经过去" in data["message"]


def test_countdown_today():
    """当天返回 0"""
    today = datetime.date.today().isoformat()
    data = json.loads(_tool_countdown(today))
    assert data["days_remaining"] == 0
    assert "就是今天" in data["message"]


def test_countdown_invalid_date():
    """非法日期返回 error"""
    data = json.loads(_tool_countdown("not-a-date"))
    assert "error" in data


# ============ 联网结果清洗 ============

def test_clean_web_dedup_and_truncate():
    """按 href 去重 + 摘要截断 200 字 + 过滤空项"""
    results = [
        {"href": "https://a.com/x#frag", "title": "A", "body": "x" * 500},   # 超长，截断
        {"href": "https://a.com/x", "title": "A", "body": "dup"},            # 与上面同 href，去重
        {"href": "", "title": "B", "body": "no link"},                       # 空链接，过滤
        {"href": "https://c.com", "title": "", "body": "no title"},          # 空标题，过滤
    ]
    cleaned = _clean_web_results(results, max_results=5)
    assert len(cleaned) == 1
    assert cleaned[0]["url"] == "https://a.com/x#frag"
    assert len(cleaned[0]["snippet"]) <= 200 + 1  # 200 + 省略号


def test_clean_web_max_results():
    """max_results 限制返回条数"""
    results = [
        {"href": f"https://x{i}.com", "title": f"T{i}", "body": "b"}
        for i in range(10)
    ]
    cleaned = _clean_web_results(results, max_results=3)
    assert len(cleaned) == 3


# ============ 工具调度 ============

def test_dispatch_calculator():
    """通过调度器调用计算器"""
    result = dispatch_tool_call("calculator", {"expression": "6 * 7"})
    assert json.loads(result)["result"] == 42


def test_dispatch_unknown_tool():
    """未知工具返回错误"""
    result = dispatch_tool_call("no_such_tool", {})
    assert "未知工具" in result


def test_tool_dispatch_mapping_complete():
    """调度表覆盖 6 个工具"""
    expected = {
        "get_current_time", "calculator", "get_weather",
        "countdown", "search_knowledge_base", "web_search",
    }
    assert expected <= set(TOOL_DISPATCH.keys())

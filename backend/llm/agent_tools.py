"""Agent 工具实现 + 注册。工具以 ToolSpec 注册到 ToolRegistry，由 AgentEngine 统一调度。
    注意：create_plan / update_todo 依赖每会话的 AgentState.plan，通过 state 参数传入。
"""

import sys
import os

import json
import re
import math
import datetime
import urllib.request
import urllib.parse

from backend.RAG.hybrid_retrieve import hybrid_retrieve_with_source
from config import TOOLS, WEB_SEARCH_TOP_K

# ========== 工具实现（纯函数，plan 工具通过 state 参数）==========

def _tool_get_current_time(timezone: str = "+8") -> str:
    match = re.search(r'([+-]?\d+)', str(timezone).replace(" ", ""))
    if match:
        offset_hours = int(match.group(1))
    else:
        offset_hours = 8
    offset_hours = max(-12, min(14, offset_hours))
    tz = datetime.timezone(datetime.timedelta(hours=offset_hours))
    now = datetime.datetime.now(tz)
    weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    return json.dumps({
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "weekday": weekdays[now.weekday()],
        "timezone": f"UTC{timezone}",
    }, ensure_ascii=False)


def _tool_calculator(expression: str) -> str:
    allowed_names = {
        "abs": abs, "round": round, "min": min, "max": max,
        "sqrt": math.sqrt, "pow": pow, "log": math.log,
        "log2": math.log2, "log10": math.log10,
        "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "asin": math.asin, "acos": math.acos, "atan": math.atan,
        "pi": math.pi, "e": math.e,
        "ceil": math.ceil, "floor": math.floor,
        "factorial": math.factorial, "gcd": math.gcd,
    }
    # 安全检查：限制输入长度，防止大数幂运算 DoS（如 9**9**9**9）
    if len(expression) > 200:
        return json.dumps({"expression": expression[:50] + "…",
                           "error": "表达式过长（>200 字符），请简化后重试"}, ensure_ascii=False)
    # 仅允许安全字符（数字、运算符、小数点、空格、括号、math 函数名）
    if not re.match(r'^[\d+\-*/%().,eEpi\s_a-z]+$', expression, re.IGNORECASE):
        return json.dumps({"expression": expression,
                           "error": "表达式包含不允许的字符"}, ensure_ascii=False)
    try:
        result = eval(expression, {"__builtins__": {}}, allowed_names)
        return json.dumps({"expression": expression, "result": result}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"expression": expression, "error": f"计算失败：{e}"}, ensure_ascii=False)


def _tool_get_weather(city: str) -> str:
    try:
        encoded_city = urllib.parse.quote(city)
        url = f"https://wttr.in/{encoded_city}?format=j1"
        req = urllib.request.Request(url, headers={"User-Agent": "curl/7.68.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        current = data["current_condition"][0]
        area = data["nearest_area"][0]
        return json.dumps({
            "city": area["areaName"][0]["value"],
            "country": area["country"][0]["value"],
            "temperature_c": current["temp_C"],
            "feels_like_c": current["FeelsLikeC"],
            "humidity": f"{current['humidity']}%",
            "description": current["weatherDesc"][0]["value"],
            "wind_speed_kmph": current["windspeedKmph"],
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"city": city, "error": f"天气查询失败：{e}"}, ensure_ascii=False)


def _tool_countdown(target_date: str, event_name: str = "") -> str:
    try:
        target = datetime.datetime.strptime(target_date, "%Y-%m-%d").date()
        today = datetime.date.today()
        delta = (target - today).days
        if delta > 0:
            msg = f"距离{event_name or target_date}还有 {delta} 天"
        elif delta == 0:
            msg = f"{event_name or target_date}就是今天！"
        else:
            msg = f"{event_name or target_date}已经过去了 {abs(delta)} 天"
        return json.dumps({
            "target_date": target_date, "event_name": event_name,
            "days_remaining": delta, "message": msg,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": f"日期解析失败：{e}"}, ensure_ascii=False)


def _tool_search_knowledge_base(query: str, top_k: int = 3, source: str = None) -> str:
    try:
        docs = hybrid_retrieve_with_source(query, top_k=top_k, source=source)
        if not docs:
            return json.dumps({"query": query, "hits": 0, "documents": []}, ensure_ascii=False)
        return json.dumps({"query": query, "hits": len(docs), "documents": docs}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"query": query, "error": f"知识库检索失败：{e}"}, ensure_ascii=False)


def _clean_web_results(results: list, max_results: int) -> list[dict]:
    seen = set()
    cleaned = []
    for r in results:
        href = (r.get("href") or "").strip()
        title = (r.get("title") or "").strip()
        body = (r.get("body") or "").strip()
        key = href.split("#")[0]
        if not href or not title or key in seen:
            continue
        seen.add(key)
        if len(body) > 200:
            body = body[:200] + "…"
        cleaned.append({"title": title, "url": href, "snippet": body})
        if len(cleaned) >= max_results:
            break
    return cleaned


def _tool_web_search(query: str, max_results: int = WEB_SEARCH_TOP_K) -> str:
    try:
        from ddgs import DDGS
    except ImportError:
        return json.dumps({"query": query, "error": "联网搜索未启用（缺少 ddgs 库）"}, ensure_ascii=False)
    try:
        max_results = max(1, min(5, int(max_results)))
        results = DDGS().text(query, max_results=max_results, backend="auto")
        cleaned = _clean_web_results(results, max_results)
        return json.dumps({"query": query, "hits": len(cleaned), "results": cleaned}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"query": query, "error": f"联网搜索失败：{e}"}, ensure_ascii=False)


def _tool_create_plan(goal: str, steps: list, state=None) -> str:
    """创建计划：写入每会话 state.plan（state 由引擎注入）"""
    if state is None:
        return json.dumps({"error": "缺少会话状态（state）"}, ensure_ascii=False)
    return state.plan.create(goal, steps)


def _tool_update_todo(step_index: int, result_summary: str, state=None) -> str:
    if state is None:
        return json.dumps({"error": "缺少会话状态（state）"}, ensure_ascii=False)
    return state.plan.update(step_index, result_summary)


# ========== 工具参数 Schema（复用 config.TOOLS 中的定义）==========

def _schema_for(name: str) -> dict:
    for t in TOOLS:
        if t["function"]["name"] == name:
            return t["function"]["parameters"]
    return {"type": "object", "properties": {}, "required": []}


# ========== 工具注册表 ==========

def register_all_tools(registry) -> None:
    """把全部工具注册进 ToolRegistry"""
    from backend.agent.tool_spec import ToolSpec

    registry.register(ToolSpec(
        name="get_current_time", description="获取当前日期和时间，当用户询问现在几点、今天日期、星期几时调用",
        parameters=_schema_for("get_current_time"), executor=_tool_get_current_time,
    ))
    registry.register(ToolSpec(
        name="calculator", description="数学计算器，支持四则运算、幂运算、开方、三角函数等。当用户需要数学计算时调用",
        parameters=_schema_for("calculator"), executor=_tool_calculator,
    ))
    registry.register(ToolSpec(
        name="get_weather", description="查询指定城市的当前天气信息，当用户询问天气、气温、是否下雨时调用",
        parameters=_schema_for("get_weather"), executor=_tool_get_weather,
    ))
    registry.register(ToolSpec(
        name="countdown", description="计算距离某个目标日期还有多少天，当用户问'距离XX还有几天'时调用",
        parameters=_schema_for("countdown"), executor=_tool_countdown,
    ))
    registry.register(ToolSpec(
        name="search_knowledge_base",
        description="在知识库（已上传的参考资料）中检索相关内容。返回带来源(source)的知识片段",
        parameters=_schema_for("search_knowledge_base"), executor=_tool_search_knowledge_base,
    ))
    registry.register(ToolSpec(
        name="web_search", description="联网搜索互联网上的实时信息，返回标题、链接、摘要",
        parameters=_schema_for("web_search"), executor=_tool_web_search,
    ))
    registry.register(ToolSpec(
        name="create_plan",
        description="【规划】当用户提出的任务需要多个步骤才能完成时，先调用本工具把任务拆解成有序的执行步骤计划",
        parameters=_schema_for("create_plan"), executor=_tool_create_plan,
    ))
    registry.register(ToolSpec(
        name="update_todo",
        description="【更新进度】每完成计划中的一个步骤后调用，把该步骤标记为已完成，并记录该步得到的关键结论",
        parameters=_schema_for("update_todo"), executor=_tool_update_todo,
    ))


# ========== 向后兼容（旧测试仍引用）==========

TOOL_DISPATCH = {}


def _build_dispatch_from_registry(registry) -> dict:
    """从 registry 构造旧式同步调度表（供兼容测试/旧代码）"""
    d = {}
    for name in registry.names():
        spec = registry.get(name)
        def _make(n):
            return lambda **kw: registry.execute(n, kw)
        d[name] = _make(name)
    return d


def dispatch_tool_call(tool_name: str, arguments: dict) -> str:
    """旧式调度入口：兼容测试用（走全局 registry）"""
    return _default_registry.execute(tool_name, arguments)


# 全局默认 registry + 一次性注册
_default_registry = None


def get_default_registry():
    global _default_registry
    if _default_registry is None:
        from backend.agent.tool_spec import ToolRegistry
        _default_registry = ToolRegistry()
        register_all_tools(_default_registry)
        TOOL_DISPATCH.update(_build_dispatch_from_registry(_default_registry))
    return _default_registry


# 模块加载时初始化默认 registry（保持 get_default_registry 惰性）
get_default_registry()

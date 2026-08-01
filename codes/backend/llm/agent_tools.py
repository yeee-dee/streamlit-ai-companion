# Agent 工具定义 + 实现 + 调度

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import json
import re
import math
import datetime
import urllib.request
import urllib.parse

from backend.llm import get_client, build_system_prompt
from backend.RAG.hybrid_retrieve import hybrid_retrieve_with_source
from config import MODEL_NAME, TOOLS, WEB_SEARCH_TOP_K, WEB_SEARCH_TIMEOUT

# ========== 工具实现 ==========

def _tool_get_current_time(timezone: str = "+8") -> str:
    """获取当前时间，支持 +8 / -5 / UTC+8 / GMT+8 等格式"""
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
        "timezone": f"UTC{timezone}"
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
            "target_date": target_date,
            "event_name": event_name,
            "days_remaining": delta,
            "message": msg
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": f"日期解析失败：{e}"}, ensure_ascii=False)


def _tool_search_knowledge_base(query: str, top_k: int = 3, source: str = None) -> str:
    """
    知识库检索：对用户问题做混合检索（向量语义 + BM25 关键词 + RRF 融合）
    返回带来源(source)的知识片段，供回答时引用。
    source: 可选，指定只检索某个文档（多知识库隔离）
    """
    try:
        docs = hybrid_retrieve_with_source(query, top_k=top_k, source=source)
        if not docs:
            return json.dumps({"query": query, "hits": 0, "documents": []}, ensure_ascii=False)
        return json.dumps({
            "query": query,
            "hits": len(docs),
            "documents": docs,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"query": query, "error": f"知识库检索失败：{e}"}, ensure_ascii=False)


def _clean_web_results(results: list, max_results: int) -> list[dict]:
    """
    联网搜索结果清洗（第3项优化）：
    1. 按链接去重，避免同一站点重复条目
    2. 截断摘要 body，控制 token 消耗
    3. 过滤空标题/空链接的结果
    """
    seen = set()
    cleaned = []
    for r in results:
        href = (r.get("href") or "").strip()
        title = (r.get("title") or "").strip()
        body = (r.get("body") or "").strip()
        # 去重：同一 href 只保留一条
        key = href.split("#")[0]
        if not href or not title or key in seen:
            continue
        seen.add(key)
        # 截断正文，保留关键信息
        if len(body) > 200:
            body = body[:200] + "…"
        cleaned.append({
            "title": title,
            "url": href,
            "snippet": body,
        })
        if len(cleaned) >= max_results:
            break
    return cleaned


def _tool_web_search(query: str, max_results: int = WEB_SEARCH_TOP_K) -> str:
    """
    联网搜索：调用 DuckDuckGo 搜索互联网信息
    返回清洗后的结果（标题/链接/摘要），供回答引用。
    """
    try:
        from ddgs import DDGS  # 懒加载：仅在真正联网搜索时才导入
    except ImportError:
        return json.dumps({"query": query, "error": "联网搜索未启用（缺少 ddgs 库）"}, ensure_ascii=False)
    try:
        max_results = max(1, min(5, int(max_results)))
        results = DDGS().text(query, max_results=max_results, backend="auto")
        cleaned = _clean_web_results(results, max_results)
        return json.dumps({
            "query": query,
            "hits": len(cleaned),
            "results": cleaned,
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"query": query, "error": f"联网搜索失败：{e}"}, ensure_ascii=False)


# ========== 工具调度器 ==========

TOOL_DISPATCH = {
    "get_current_time": _tool_get_current_time,
    "calculator": _tool_calculator,
    "get_weather": _tool_get_weather,
    "countdown": _tool_countdown,
    "search_knowledge_base": _tool_search_knowledge_base,
    "web_search": _tool_web_search,
}


def dispatch_tool_call(tool_name: str, arguments: dict) -> str:
    """
    根据工具名分发调用，返回工具执行结果字符串
    未知工具返回错误提示
    """
    func = TOOL_DISPATCH.get(tool_name)
    if func is None:
        return json.dumps({"error": f"未知工具：{tool_name}"}, ensure_ascii=False)
    try:
        return func(**arguments)
    except Exception as e:
        return json.dumps({"error": f"工具执行异常：{e}"}, ensure_ascii=False)


# ========== 带工具调用的对话（Agent 循环）==========

def _build_tools(enable_web_search: bool) -> list:
    """
    根据联网搜索开关构建传给 LLM 的工具列表。
    关闭时剔除 web_search 工具，Agent 将无法调用联网搜索。
    """
    if enable_web_search:
        return TOOLS
    return [t for t in TOOLS if t["function"]["name"] != "web_search"]


def chat_with_tools(messages: list, max_rounds: int = 5, enable_web_search: bool = True) -> str:
    """
    带 function calling 的完整对话流程：
    1. 发送消息给 LLM（非流式，携带 tools 定义）
    2. 若 LLM 返回 tool_calls → 执行工具 → 将结果追加到 messages → 再次请求
    3. 若 LLM 返回普通文本 → 结束循环，返回最终回复
    最多循环 max_rounds 轮，防止无限调用
    """
    client = get_client()
    messages = list(messages)
    tools = _build_tools(enable_web_search)

    for _ in range(max_rounds):
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            stream=False,
        )

        choice = response.choices[0]
        assistant_msg = choice.message

        if choice.finish_reason == "tool_calls" or assistant_msg.tool_calls:
            messages.append(assistant_msg)

            for tool_call in assistant_msg.tool_calls:
                fn_name = tool_call.function.name
                try:
                    fn_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    fn_args = {}

                tool_result = dispatch_tool_call(fn_name, fn_args)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": tool_result,
                })
        else:
            return assistant_msg.content or ""

    return assistant_msg.content or "（工具调用轮次已达上限）"


def chat_with_tools_stream(messages: list, max_rounds: int = 5, enable_web_search: bool = True):
    """工具模式 + 最终回复流式输出"""
    client = get_client()
    messages = list(messages)
    tools = _build_tools(enable_web_search)
    for _ in range(max_rounds):
        response = client.chat.completions.create(
            model=MODEL_NAME, messages=messages,
            tools=tools, tool_choice="auto", stream=False,
        )
        choice = response.choices[0]
        assistant_msg = choice.message
        if choice.finish_reason == "tool_calls" or assistant_msg.tool_calls:
            messages.append(assistant_msg)
            for tool_call in assistant_msg.tool_calls:
                fn_name = tool_call.function.name
                try:
                    fn_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    fn_args = {}
                tool_result = dispatch_tool_call(fn_name, fn_args)
                messages.append({
                    "role": "tool", "tool_call_id": tool_call.id,
                    "content": tool_result,
                })
        else:
            stream_resp = client.chat.completions.create(
                model=MODEL_NAME, messages=messages, stream=True,
            )
            for chunk in stream_resp:
                if chunk.choices[0].delta.content is not None:
                    yield chunk.choices[0].delta.content
            return
    stream_resp = client.chat.completions.create(
        model=MODEL_NAME, messages=messages, stream=True,
    )
    for chunk in stream_resp:
        if chunk.choices[0].delta.content is not None:
            yield chunk.choices[0].delta.content

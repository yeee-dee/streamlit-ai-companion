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

from backend.llm._init_ import get_client, build_system_prompt
from config import MODEL_NAME, TOOLS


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


# ========== 工具调度器 ==========

TOOL_DISPATCH = {
    "get_current_time": _tool_get_current_time,
    "calculator": _tool_calculator,
    "get_weather": _tool_get_weather,
    "countdown": _tool_countdown,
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

def chat_with_tools(messages: list, max_rounds: int = 5) -> str:
    """
    带 function calling 的完整对话流程：
    1. 发送消息给 LLM（非流式，携带 tools 定义）
    2. 若 LLM 返回 tool_calls → 执行工具 → 将结果追加到 messages → 再次请求
    3. 若 LLM 返回普通文本 → 结束循环，返回最终回复
    最多循环 max_rounds 轮，防止无限调用
    """
    client = get_client()
    messages = list(messages)

    for _ in range(max_rounds):
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=TOOLS,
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


def chat_with_tools_stream(messages: list, max_rounds: int = 5):
    """工具模式 + 最终回复流式输出"""
    client = get_client()
    messages = list(messages)
    for _ in range(max_rounds):
        response = client.chat.completions.create(
            model=MODEL_NAME, messages=messages,
            tools=TOOLS, tool_choice="auto", stream=False,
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

# agent工具

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from openai import OpenAI
from config import DEEPSEEK_API_KEY, BASE_URL, MODEL_NAME, SYSTEM_PROMPT

# 模块级客户端单例，避免每次调用都新建
_client = None


def get_client():
    """获取OpenAI客户端（单例模式）"""
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=DEEPSEEK_API_KEY,
            base_url=BASE_URL
        )
    return _client


def chat_completion(messages: list, stream: bool = True):
    """调用聊天补全接口"""
    client = get_client()
    return client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        stream=stream,
        reasoning_effort="high",
        extra_body={"thinking": {"type": "enabled"}}
    )


def build_system_prompt(nick_name: str, character: str) -> str:
    """
    构建系统提示词
    参数传入，不直接读 session_state
    """
    nick = nick_name.strip()
    char = character.strip()
    return SYSTEM_PROMPT.format(nick=nick, char=char)


def chat_completion_stream(messages: list):
    """流式聊天补全，返回生成器"""
    return chat_completion(messages, stream=True)


def chat_completion_sync(messages: list) -> str:
    """非流式聊天补全，返回完整文本"""
    client = get_client()
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        stream=False,
    )
    return response.choices[0].message.content or ""
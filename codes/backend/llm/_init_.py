# agent工具

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from openai import OpenAI
from config import DEEPSEEK_API_KEY, BASE_URL, MODEL_NAME, SYSTEM_PROMPT


def get_client():
    """获取OpenAI客户端"""
    return OpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url=BASE_URL
    )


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
"""LLM 层：多模型网关 + Provider 抽象 + Agent 工具

兼容旧接口：get_client / chat_completion / chat_completion_stream / chat_completion_sync
保留供前端普通流式模式与旧代码使用。
"""

import sys
import os

from config import DEFAULT_MODEL, SYSTEM_PROMPT
from backend.llm.gateway import LLMGateway, build_default_gateway

# ========== 网关单例 ==========
_gateway: LLMGateway | None = None


def get_gateway() -> LLMGateway:
    """获取全局 LLM 网关（懒加载）"""
    global _gateway
    if _gateway is None:
        _gateway = build_default_gateway()
    return _gateway


# ========== 向后兼容：单客户端（仅 DeepSeek）==========
_client = None


def get_client():
    """向后兼容：返回 DeepSeek OpenAI 客户端（旧代码用）"""
    global _client
    if _client is None:
        from openai import OpenAI
        from config import DEEPSEEK_API_KEY, BASE_URL
        _client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=BASE_URL)
    return _client


def build_system_prompt(nick_name: str, character: str) -> str:
    """构建系统提示词"""
    nick = (nick_name or "").strip()
    char = (character or "").strip()
    return SYSTEM_PROMPT.format(nick=nick, char=char)


def chat_completion(messages: list, stream: bool = True, model: str = None):
    """普通流式聊天（无工具），走网关"""
    return get_gateway().stream_chat(messages, model=model) if stream else \
        get_gateway().chat(messages, model=model).content or ""


def chat_completion_stream(messages: list):
    return get_gateway().stream_chat(messages)


def chat_completion_sync(messages: list) -> str:
    return get_gateway().chat(messages).content or ""


__all__ = [
    "get_gateway", "build_default_gateway", "LLMGateway",
    "get_client", "build_system_prompt",
    "chat_completion", "chat_completion_stream", "chat_completion_sync",
]

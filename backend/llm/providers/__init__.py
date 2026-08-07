"""LLM Provider 注册入口"""

from backend.llm.providers.deepseek import DeepSeekProvider
from backend.llm.providers.openai import OpenAIProvider
from backend.llm.providers.dashscope import DashScopeProvider

__all__ = ["DeepSeekProvider", "OpenAIProvider", "DashScopeProvider"]

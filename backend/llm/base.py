"""LLM Provider 抽象层：屏蔽不同厂商 API 差异"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class LLMToolCall:
    """一次工具调用"""
    id: str
    name: str
    arguments: str  # JSON 字符串


@dataclass
class LLMResult:
    """统一的 LLM 返回结构"""
    content: str | None = None
    finish_reason: str | None = None          # stop / tool_calls / ...
    tool_calls: list[LLMToolCall] | None = None
    usage: dict | None = None                 # {prompt_tokens, completion_tokens, total_tokens}
    model: str = ""


class LLMProvider(ABC):
    """LLM 提供方抽象接口"""

    name: str = "base"

    @abstractmethod
    def chat(self, messages: list, tools: list | None = None,
             tool_choice: str = "auto", model: str | None = None,
             **kwargs) -> LLMResult:
        """非流式对话（含 function calling）"""

    @abstractmethod
    def stream_chat(self, messages: list, model: str | None = None,
                    **kwargs):
        """流式对话，逐 token 产出"""

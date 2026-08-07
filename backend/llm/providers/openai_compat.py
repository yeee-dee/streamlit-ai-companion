"""OpenAI 兼容协议 Provider 基类：各家厂商使用 OpenAI 兼容接口时复用本类"""

import json
import os

from openai import OpenAI

from backend.llm.base import LLMProvider, LLMResult, LLMToolCall


class OpenAICompatProvider(LLMProvider):
    """基于 OpenAI 兼容接口的 Provider 基类"""

    name: str = "openai-compat"

    def __init__(self, base_url: str, api_key_env: str, default_model: str = None,
                 name: str = None):
        self.name = name or self.name
        self._base_url = base_url
        self._api_key_env = api_key_env
        self._default_model = default_model
        self._client = OpenAI(
            api_key=os.getenv(api_key_env),
            base_url=base_url,
            timeout=60,
            max_retries=0,  # 重试由网关统一控制
        )

    # ---------- 非流式 ----------
    def chat(self, messages: list, tools: list | None = None,
             tool_choice: str = "auto", model: str | None = None,
             **kwargs) -> LLMResult:
        model = model or self._default_model
        resp = self._client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice=tool_choice,
            stream=False,
            **kwargs,
        )
        return self._parse_response(resp, model)

    # ---------- 流式 ----------
    def stream_chat(self, messages: list, model: str | None = None, **kwargs):
        model = model or self._default_model
        resp = self._client.chat.completions.create(
            model=model,
            messages=messages,
            stream=True,
            **kwargs,
        )
        for chunk in resp:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta.content is not None:
                yield delta.content

    # ---------- 解析 ----------
    def _parse_response(self, resp, model: str) -> LLMResult:
        choice = resp.choices[0]
        msg = choice.message

        tool_calls = None
        if getattr(msg, "tool_calls", None):
            tool_calls = [
                LLMToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments=tc.function.arguments or "",
                )
                for tc in msg.tool_calls
            ]

        usage = None
        if getattr(resp, "usage", None):
            usage = {
                "prompt_tokens": resp.usage.prompt_tokens,
                "completion_tokens": resp.usage.completion_tokens,
                "total_tokens": resp.usage.total_tokens,
            }

        return LLMResult(
            content=msg.content,
            finish_reason=choice.finish_reason,
            tool_calls=tool_calls,
            usage=usage,
            model=model,
        )

    def serialize_tool_calls_for_history(self, msg, model: str) -> dict:
        """把 assistant 消息（含 tool_calls）转成可追加到 messages 的 dict"""
        from openai.types.chat import ChatCompletionMessage
        tool_calls = []
        for tc in (msg.tool_calls or []):
            tool_calls.append({
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments or ""},
            })
        out = {"role": "assistant", "content": msg.content}
        if tool_calls:
            out["tool_calls"] = tool_calls
        return out

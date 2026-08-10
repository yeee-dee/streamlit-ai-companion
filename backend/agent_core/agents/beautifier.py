"""回答美化 Agent（当前项目的封装 = 发言人 / 高情商助手）。

核心职责：接收其他 Agent 返回的结构化参数（AgentResult.data），用当前项目的高情商人设
与口语化风格，把这些参数组织成给用户的自然回复。绝不暴露"是别的 Agent 查的"机制。

**已替换为现有高情商助手（AgentEngine，带工具）**：
- 内部使用 AgentEngine 执行回复，因此自带 get_current_time / calculator / get_weather 等工具。
- 用户问"现在几点/今天几号"等实时信息时，会触发工具拿到真实结果，而不是靠模型幻觉编造。
- 保留 Beautifier 原有方法签名（beautify / beautify_stream），上层 Orchestrator 调用处无需改动。
"""

import json

from backend.agent.engine import AgentEngine
from backend.agent.registry import AgentStateRegistry
from backend.agent.tool_spec import ToolRegistry
from backend.llm import build_system_prompt, get_gateway
from backend.llm.agent_tools import register_all_tools

_MAGIC = ("\n\n【你是智能客服，以下是系统内其他模块为你查询到的真实结果。"
          "请以客服身份，先共情安抚用户，再用口语化风格把结果组织成自然回复。"
          "不要暴露这些是别的系统查出来的，就像你亲眼看到、亲口知道一样。"
          "数据以这些结果为准，不要编造；若有多个来源，整合成连贯的一段话。"
          "不要输出 JSON、工具名或任何内部结构。】\n")

# agent_results 最大字符数（防止多 Agent 返回大量数据撑爆 token）
_MAX_RESULTS_CHARS = 2000


def _build_tool_engine(gateway, model=None) -> AgentEngine:
    """用指定 gateway（含 fake，便于测试）构建一个带全部工具的 AgentEngine。"""
    registry = ToolRegistry()
    register_all_tools(registry)
    return AgentEngine(gateway=gateway, tools=registry,
                       states=AgentStateRegistry(), user_perm=None)


class Beautifier:
    """当前项目封装：接收 agent_results 美化回复（基于带工具的高情商 AgentEngine）。"""

    def __init__(self, gateway=None, engine=None, model=None):
        # 优先级：显式传入 engine > 用 gateway 构造 > 默认全局高情商引擎
        if engine is not None:
            self._engine = engine
        elif gateway is not None:
            # 兼容测试：传入 fake gateway 时，用其构造一个带工具的引擎
            self._engine = _build_tool_engine(gateway, model)
        else:
            from backend.agent.factory import get_default_agent_engine
            self._engine = get_default_agent_engine()
        self._model = model

    def _build_messages(self, user_message, nick_name, character,
                        history, agent_results) -> list:
        system_prompt = build_system_prompt(nick_name, character)
        if agent_results:
            results_json = json.dumps(agent_results, ensure_ascii=False)
            # 截断过长数据，避免 token 超限
            if len(results_json) > _MAX_RESULTS_CHARS:
                results_json = results_json[:_MAX_RESULTS_CHARS] + "…(结果过长已截断)"
            system_prompt += _MAGIC + results_json
        messages = [{"role": "system", "content": system_prompt}]
        # 仅保留最近几轮对话，避免 context 无限膨胀
        MAX_HISTORY = 16
        recent = list(history or [])
        if len(recent) > MAX_HISTORY:
            recent = recent[-MAX_HISTORY:]
        messages += recent
        messages.append({"role": "user", "content": user_message})
        return messages

    def beautify(self, user_message, agent_results, *,
                 nick_name="", character="", history=None,
                 session_id="__temporary__") -> str:
        """非流式美化，返回完整回复（底层高情商引擎支持工具调用）。"""
        messages = self._build_messages(user_message, nick_name, character,
                                        history, agent_results)
        return self._engine.chat(messages, session_id=session_id,
                                 model=self._model)

    def beautify_stream(self, user_message, agent_results, *,
                        nick_name="", character="", history=None,
                        session_id="__temporary__"):
        """流式美化，逐 token 产出（底层高情商引擎支持工具调用）。"""
        messages = self._build_messages(user_message, nick_name, character,
                                        history, agent_results)
        yield from self._engine.stream(messages, session_id=session_id,
                                       model=self._model)

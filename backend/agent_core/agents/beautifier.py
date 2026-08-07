"""回答美化 Agent（当前项目的封装 = 发言人）。

核心职责：接收其他 Agent 返回的结构化参数（AgentResult.data），用当前项目的高情商人设
与口语化风格，把这些参数组织成给用户的自然回复。绝不暴露"是别的 Agent 查的"机制。

复用现有：build_system_prompt（高情商人设）、LLM 网关（流式/非流式）。
"""

import json

from backend.llm import build_system_prompt, get_gateway

_MAGIC = ("\n\n【你是智能客服，以下是系统内其他模块为你查询到的真实结果。"
          "请以客服身份，先共情安抚用户，再用口语化风格把结果组织成自然回复。"
          "不要暴露这些是别的系统查出来的，就像你亲眼看到、亲口知道一样。"
          "数据以这些结果为准，不要编造；若有多个来源，整合成连贯的一段话。"
          "不要输出 JSON、工具名或任何内部结构。】\n")

# agent_results 最大字符数（防止多 Agent 返回大量数据撑爆 token）
_MAX_RESULTS_CHARS = 2000


class Beautifier:
    """当前项目封装：接收 agent_results 美化回复（支持流式/非流式）。"""

    def __init__(self, gateway=None, model=None):
        # gateway 可注入（测试用 fake），默认用全局网关
        self._gateway = gateway if gateway is not None else get_gateway()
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
                 nick_name="", character="", history=None) -> str:
        """非流式美化，返回完整回复"""
        messages = self._build_messages(user_message, nick_name, character,
                                        history, agent_results)
        result = self._gateway.chat(messages, model=self._model)
        return (result.content or "") if result else ""

    def beautify_stream(self, user_message, agent_results, *,
                        nick_name="", character="", history=None):
        """流式美化，逐 token 产出"""
        messages = self._build_messages(user_message, nick_name, character,
                                        history, agent_results)
        yield from self._gateway.stream_chat(messages, model=self._model)

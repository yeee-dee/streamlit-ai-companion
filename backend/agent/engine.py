"""Agent 引擎：异步循环执行 tool_calls -> 工具 -> 继续，直接替换原 chat_with_tools_stream"""

import json

from backend.agent.registry import AgentStateRegistry
from backend.agent.tool_spec import ToolRegistry
from backend.llm.base import LLMResult
from backend.observability import logger
from backend.agent import memory_db


class AgentLoopLimitError(RuntimeError):
    pass


class AgentEngine:
    """统一 Agent 执行引擎。每会话独立状态，替换全局单例。"""

    def __init__(self, gateway, tools: ToolRegistry,
                 states: AgentStateRegistry | None = None,
                 max_rounds: int = 8, user_perm: str | None = None):
        self._gateway = gateway
        self._tools = tools
        self._states = states or AgentStateRegistry()
        self._max_rounds = max_rounds
        self._user_perm = user_perm

    # ---------- 上下文注入 ----------
    def _build_tools(self, enable_web_search: bool) -> list:
        schemas = self._tools.schemas(self._user_perm)
        if not enable_web_search:
            schemas = [t for t in schemas if t["function"]["name"] != "web_search"]
        return schemas

    def _inject_context(self, messages: list, state, session_id: str) -> None:
        """注入滚动摘要 + 向量相关历史 + 计划进度"""
        memory_block = state.memory.build_system_block()
        progress = state.plan.progress_text() if state.plan.active and state.plan.steps else ""

        # 用最后一条用户消息作为 query，检索会话向量记忆
        vector_block = ""
        try:
            query = ""
            for m in reversed(messages):
                if m.get("role") == "user":
                    query = m.get("content", "")
                    break
            if query:
                hits = memory_db.query_relevant(session_id, query)
                if hits:
                    vector_block = "\n".join(f"- {h}" for h in hits[:5])
        except Exception as e:
            logger.warning("vector_memory_query_error", error=str(e))

        for msg in reversed(messages):
            if msg.get("role") == "system":
                base = msg["content"].split("\n\n【当前计划进度】")[0] \
                    .split("\n\n【历史摘要】")[0] \
                    .split("\n\n【相关历史记忆】")[0]
                additions = []
                if memory_block:
                    additions.append(f"\n\n【历史摘要】\n{memory_block}")
                if vector_block:
                    additions.append(
                        f"\n\n【相关历史记忆】\n{vector_block}\n"
                        "（这是从本会话历史中检索到的相关片段，仅作参考。若与用户当前问题无关可忽略，"
                        "不要输出给用户）"
                    )
                if progress:
                    additions.append("\n\n【当前计划进度】\n" + progress +
                                     "\n（这是仅供你参考的内部进度，请基于它继续完成剩余步骤，"
                                     "最后整合成自然语言回答用户，不要把此清单输出给用户）")
                msg["content"] = base + "".join(additions)
                break

    # ---------- 执行工具 ----------
    def _execute_tools(self, messages: list, tool_calls: list, state) -> None:
        for tc in tool_calls:
            try:
                args = json.loads(tc.arguments) if tc.arguments else {}
            except json.JSONDecodeError:
                args = {}
            result = self._tools.execute(tc.name, args, self._user_perm, state=state)
            state.tool_call_log.append({"name": tc.name, "args": args})
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": result,
            })

    # ---------- 非流式 ----------
    def chat(self, messages: list, session_id: str,
             max_rounds: int = None, enable_web_search: bool = True,
             model: str | None = None) -> str:
        state = self._states.get_or_create(session_id)
        messages = list(messages)
        tools = self._build_tools(enable_web_search)

        last_content = ""
        for _ in range(max_rounds or self._max_rounds):
            self._inject_context(messages, state, session_id)
            result: LLMResult = self._gateway.chat(messages, tools=tools, model=model)
            last_content = result.content or ""

            if result.tool_calls:
                # 把 assistant 消息（含 tool_calls）追加到历史
                messages.append(self._serialize_assistant(result))
                self._execute_tools(messages, result.tool_calls, state)
            else:
                break
        else:
            last_content = last_content or "（工具调用轮次已达上限）"

        self._record_memory(messages, session_id, state)
        self._states.save(session_id, state)
        return last_content

    # ---------- 流式 ----------
    def stream(self, messages: list, session_id: str,
               max_rounds: int = None, enable_web_search: bool = True,
               model: str | None = None):
        """工具模式 + 最终回复流式输出"""
        state = self._states.get_or_create(session_id)
        messages = list(messages)
        tools = self._build_tools(enable_web_search)

        for _ in range(max_rounds or self._max_rounds):
            self._inject_context(messages, state, session_id)
            result: LLMResult = self._gateway.chat(messages, tools=tools, model=model)

            if result.tool_calls:
                messages.append(self._serialize_assistant(result))
                self._execute_tools(messages, result.tool_calls, state)
            else:
                # 最终回复：流式输出
                for token in self._gateway.stream_chat(messages, model=model):
                    yield token
                self._record_memory(messages, session_id, state)
                self._states.save(session_id, state)
                return

        # 达上限：兜底流式
        for token in self._gateway.stream_chat(messages, model=model):
            yield token
        self._record_memory(messages, session_id, state)
        self._states.save(session_id, state)

    def _record_memory(self, messages: list, session_id: str, state) -> None:
        """本轮对话结束后，写入近期记忆（滚动摘要）与会话向量记忆"""
        last_user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user = m.get("content", "")
                break
        last_assistant = ""
        for m in reversed(messages):
            if m.get("role") == "assistant":
                last_assistant = m.get("content", "")
                break

        # 近期记忆 + 滚动摘要（修复：此前 add() 从未被调用导致摘要空转）
        try:
            if last_user:
                state.memory.add("user", last_user)
            if last_assistant:
                state.memory.add("assistant", last_assistant)
        except Exception as e:
            logger.warning("memory_add_error", error=str(e))

        # 会话向量记忆（长期）
        try:
            if last_user:
                memory_db.add_message(session_id, "user", last_user)
            if last_assistant:
                memory_db.add_message(session_id, "assistant", last_assistant)
        except Exception as e:
            logger.warning("vector_memory_add_error", error=str(e))

    def _serialize_assistant(self, result: LLMResult) -> dict:
        msg = {"role": "assistant", "content": result.content}
        if result.tool_calls:
            msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.name, "arguments": tc.arguments or ""},
                }
                for tc in result.tool_calls
            ]
        return msg

    def reset_state(self, session_id: str):
        self._states.drop(session_id)
        # 同步清掉该会话的向量记忆
        try:
            memory_db.clear_session(session_id)
        except Exception as e:
            logger.warning("vector_memory_clear_error", session_id=session_id, error=str(e))

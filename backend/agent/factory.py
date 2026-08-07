"""Agent 引擎工厂：装配默认 gateway + tool registry + state registry"""

from backend.agent.engine import AgentEngine
from backend.agent.registry import AgentStateRegistry
from backend.agent.tool_spec import ToolRegistry
from backend.llm import get_gateway
from backend.llm.agent_tools import register_all_tools


_default_registry: ToolRegistry | None = None
_default_states: AgentStateRegistry | None = None


def get_default_tool_registry() -> ToolRegistry:
    global _default_registry
    if _default_registry is None:
        _default_registry = ToolRegistry()
        register_all_tools(_default_registry)
    return _default_registry


def get_default_state_registry() -> AgentStateRegistry:
    global _default_states
    if _default_states is None:
        _default_states = AgentStateRegistry()
    return _default_states


def build_agent_engine(user_perm: str | None = None,
                       max_rounds: int = 8) -> AgentEngine:
    return AgentEngine(
        gateway=get_gateway(),
        tools=get_default_tool_registry(),
        states=get_default_state_registry(),
        max_rounds=max_rounds,
        user_perm=user_perm,
    )


def get_default_agent_engine(user_perm: str | None = None) -> AgentEngine:
    """获取/构建默认引擎"""
    return build_agent_engine(user_perm)

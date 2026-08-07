"""Agent 注册中心：登记 / 按能力查询 / 列出所有干活 Agent"""

from backend.agent_core.base import BaseAgent


class AgentRegistry:
    """登记各 Agent，供 orchestrator 按意图/能力路由"""

    def __init__(self):
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> BaseAgent:
        self._agents[agent.name] = agent
        return agent

    def get(self, name: str) -> BaseAgent | None:
        return self._agents.get(name)

    def all(self) -> list[BaseAgent]:
        return list(self._agents.values())

    def by_capability(self, capability: str) -> list[BaseAgent]:
        return [a for a in self._agents.values() if capability in a.capabilities]

    def names(self) -> set[str]:
        return set(self._agents.keys())

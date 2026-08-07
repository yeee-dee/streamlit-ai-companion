"""多 Agent 协同框架基础协议：AgentRequest / AgentResult / BaseAgent。

约定：
- 干活型 Agent（如 order_agent）负责获取真实数据，返回结构化参数到 AgentResult.data；
- 当前项目（beautifier）专职把各 Agent 返回的参数"说成人话"。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class AgentRequest:
    """一次 Agent 调用请求"""
    user_message: str                     # 用户原始提问
    session_id: str = "__temporary__"
    intent: str = ""                      # 意图（可由 orchestrator 注入）
    extra: dict = field(default_factory=dict)   # 额外参数（如订单号）


@dataclass
class AgentResult:
    """Agent 干活后的结构化结果"""
    agent: str                            # "order" / "after_sales" / "kb" ...
    status: str = "ok"                    # "ok" / "error" / "not_found"
    data: dict | None = None              # 结构化参数（核心，交给 beautifier）
    message: str = ""                     # 给编排器看的简要说明


class BaseAgent(ABC):
    """Agent 抽象基类：干活型 Agent 继承实现 run()"""

    name: str = "base"
    description: str = ""
    capabilities: list[str] = []

    @abstractmethod
    def run(self, request: AgentRequest) -> AgentResult:
        """执行任务，返回结构化结果"""
        raise NotImplementedError

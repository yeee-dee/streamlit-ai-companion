"""转人工 Agent（干活型）：生成转人工工单记录。

注意：当前未接入真实转人工/坐席系统，记录仅保存在内存（进程内），
不持久化。created_at 使用真实当前时间，避免编造日期。
"""

from datetime import datetime

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

_NEXT_HUMAN_ID = 1


class HumanAgent(BaseAgent):
    name = "human"
    description = "转人工：当 AI 无法解决时，生成转人工工单，由人工坐席接管"
    capabilities = ["human", "escalate"]

    def run(self, request: AgentRequest) -> AgentResult:
        global _NEXT_HUMAN_ID
        reason = (request.extra or {}).get("reason", request.user_message[:80])
        transfer_no = f"HUMAN{_NEXT_HUMAN_ID:06d}"
        _NEXT_HUMAN_ID += 1

        data = {
            "transfer_no": transfer_no,
            "reason": reason,
            "status": "待处理",
            "created_at": datetime.now().strftime("%Y-%m-%d"),
            "handler": "待分配坐席",
        }
        return AgentResult(agent=self.name, status="ok", data=data,
                           message=f"已生成转人工工单 {transfer_no}")

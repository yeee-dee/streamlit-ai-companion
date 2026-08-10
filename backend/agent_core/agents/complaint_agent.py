"""投诉建议 Agent（干活型）：记录用户投诉/建议，生成记录。

注意：当前未接入真实投诉系统，记录仅保存在内存（进程内），
不持久化。created_at 使用真实当前时间，避免编造日期。
"""

from datetime import datetime

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

_NEXT_ID = 1


class ComplaintAgent(BaseAgent):
    name = "complaint"
    description = "投诉建议：记录用户投诉或建议"
    capabilities = ["complaint", "feedback"]

    def run(self, request: AgentRequest) -> AgentResult:
        global _NEXT_ID
        complaint_id = f"CMP{_NEXT_ID:06d}"
        _NEXT_ID += 1
        t = (request.extra or {}).get("type", "投诉")
        data = {
            "complaint_id": complaint_id,
            "type": t,
            "content": request.user_message[:200],
            "status": "已记录",
            "created_at": datetime.now().strftime("%Y-%m-%d"),
        }
        return AgentResult(agent=self.name, status="ok", data=data,
                           message=f"已记录投诉建议 {complaint_id}")

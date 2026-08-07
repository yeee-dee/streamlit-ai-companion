"""投诉建议 Agent（干活型）：记录用户投诉/建议，生成记录。"""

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
            "created_at": "2026-08-08",
        }
        return AgentResult(agent=self.name, status="ok", data=data, message=f"已记录投诉建议 {complaint_id}")

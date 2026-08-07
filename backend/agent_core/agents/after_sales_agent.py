"""售后 Agent（干活型）：建工单 / 查工单状态，返回结构化参数。

当前为模拟数据源（内存字典），后续可替换为对接真实工单系统。
"""

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

# 模拟工单库
_MOCK_TICKETS = {
    "TK20260801001": {
        "ticket_no": "TK20260801001",
        "type": "退货",
        "status": "处理中",
        "created_at": "2026-08-05",
        "handler": "客服小王",
        "detail": "智能保温杯 退货申请，已安排上门取件",
    },
    "TK20260801002": {
        "ticket_no": "TK20260801002",
        "type": "换货",
        "status": "已完成",
        "created_at": "2026-07-28",
        "handler": "客服小李",
        "detail": "降噪耳机 换货完成，新机已签收",
    },
}

_NEXT_TICKET_ID = 10003  # 自增模拟


class AfterSalesAgent(BaseAgent):
    name = "after_sales"
    description = "售后工单处理：建工单、查工单状态"
    capabilities = ["after_sales", "ticket"]

    def run(self, request: AgentRequest) -> AgentResult:
        action = (request.extra or {}).get("action", "query")  # "query" / "create"
        if action == "create":
            return self._create_ticket(request)
        return self._query_ticket(request)

    def _query_ticket(self, request: AgentRequest) -> AgentResult:
        ticket_no = self._extract_ticket_no(request)
        if not ticket_no:
            return AgentResult(
                agent=self.name, status="error",
                message="未识别到工单号，可请用户提供工单号（如 TK20260801001）。",
            )
        info = _MOCK_TICKETS.get(ticket_no)
        if not info:
            return AgentResult(
                agent=self.name, status="not_found",
                data={"ticket_no": ticket_no},
                message=f"未找到工单 {ticket_no}。",
            )
        return AgentResult(agent=self.name, status="ok", data=info)

    def _create_ticket(self, request: AgentRequest) -> AgentResult:
        import re
        global _NEXT_TICKET_ID
        ticket_no = f"TK{_NEXT_TICKET_ID:08d}"
        _NEXT_TICKET_ID += 1
        # 从用户消息提取问题类型
        msg = request.user_message
        t_type = "退货" if re.search(r"退[货款]", msg) else \
                 "换货" if re.search(r"换货", msg) else \
                 "维修" if re.search(r"维修|坏了|故障", msg) else "其他"
        info = {
            "ticket_no": ticket_no,
            "type": t_type,
            "status": "已创建",
            "created_at": "2026-08-07",
            "handler": "待分配",
            "detail": f"客户反馈：{msg[:60]}",
        }
        _MOCK_TICKETS[ticket_no] = info
        return AgentResult(agent=self.name, status="ok", data=info,
                           message=f"工单 {ticket_no} 已创建")

    @staticmethod
    def _extract_ticket_no(request: AgentRequest) -> str | None:
        ticket_no = (request.extra or {}).get("ticket_no")
        if ticket_no:
            return str(ticket_no).strip()
        import re
        m = re.search(r"TK\d{6,}", request.user_message)
        return m.group(0) if m else None

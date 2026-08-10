"""售后 Agent（干活型）：建工单 / 查工单状态，返回结构化参数。

注意：当前未接入真实工单系统（无外部 API/数据库），
数据源为空，查询工单均返回"没有查询结果"提示。
后续接入真实 API 时，替换 _MOCK_TICKETS 的填充逻辑即可。
"""

import re
from datetime import datetime

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

# 数据源为空（未接入真实系统）。后续接入 API 后在此填充工单数据。
_MOCK_TICKETS = {}

_NEXT_TICKET_ID = 10003  # 自增模拟（仅用于本地生成工单号，无持久化）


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
                message=f"未查询到工单 {ticket_no} 的查询结果，请确认工单号是否正确。",
            )
        return AgentResult(agent=self.name, status="ok", data=info)

    def _create_ticket(self, request: AgentRequest) -> AgentResult:
        global _NEXT_TICKET_ID
        ticket_no = f"TK{_NEXT_TICKET_ID:08d}"
        _NEXT_TICKET_ID += 1
        # 从用户消息提取问题类型
        msg = request.user_message
        t_type = "退货" if re.search(r"退[货款]", msg) else \
                 "换货" if re.search(r"换货", msg) else \
                 "维修" if re.search(r"维修|坏了|故障", msg) else "其他"
        # created_at 用真实当前时间，避免写死假日期
        now = datetime.now().strftime("%Y-%m-%d")
        info = {
            "ticket_no": ticket_no,
            "type": t_type,
            "status": "已创建",
            "created_at": now,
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
        m = re.search(r"TK\d{6,}", request.user_message)
        return m.group(0) if m else None

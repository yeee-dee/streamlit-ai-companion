"""Agent 路由：各干活 Agent 能力独立端点（可直接调，也可由 Orchestrator 内部路由）

端点清单：
  POST /api/agents/order      订单（查/物流/催单/改地址/取消）
  POST /api/agents/ticket     售后工单（查/建）
  POST /api/agents/kb         知识库检索
  POST /api/agents/human      转人工
  POST /api/agents/coupon     优惠券/促销
  POST /api/agents/faq        常见问题匹配
  POST /api/agents/complaint  投诉建议
"""

from fastapi import APIRouter
from pydantic import BaseModel

from backend.agent_core.base import AgentRequest
from backend.agent_core.agents.order_agent import OrderAgent
from backend.agent_core.agents.after_sales_agent import AfterSalesAgent
from backend.agent_core.agents.kb_agent import KBAgent
from backend.agent_core.agents.human_agent import HumanAgent
from backend.agent_core.agents.coupon_agent import CouponAgent
from backend.agent_core.agents.faq_agent import FAQAgent
from backend.agent_core.agents.complaint_agent import ComplaintAgent

router = APIRouter(prefix="/api/agents", tags=["agents"])


class OrderQuery(BaseModel):
    action: str = "query"  # query / logistics / urge / change_address / cancel
    order_no: str | None = None
    message: str = ""
    new_address: str = ""


class TicketQuery(BaseModel):
    action: str = "query"
    ticket_no: str | None = None
    message: str = ""


class KBQuery(BaseModel):
    query: str


class HumanQuery(BaseModel):
    reason: str = ""
    message: str = ""


class CouponQuery(BaseModel):
    action: str = "list"  # list / promo
    message: str = ""


class FAQQuery(BaseModel):
    message: str


class ComplaintQuery(BaseModel):
    type: str = "投诉"  # 投诉 / 建议
    message: str = ""


@router.post("/order")
def query_order(req: OrderQuery):
    agent = OrderAgent()
    request = AgentRequest(user_message=req.message, extra={
        "action": req.action, "order_no": req.order_no,
        "new_address": req.new_address,
    })
    result = agent.run(request)
    return {"agent": result.agent, "status": result.status, "data": result.data, "message": result.message}


@router.post("/ticket")
def ticket(req: TicketQuery):
    agent = AfterSalesAgent()
    request = AgentRequest(user_message=req.message, extra={"action": req.action, "ticket_no": req.ticket_no})
    result = agent.run(request)
    return {"agent": result.agent, "status": result.status, "data": result.data, "message": result.message}


@router.post("/kb")
def search_kb(req: KBQuery):
    agent = KBAgent()
    request = AgentRequest(user_message=req.query)
    result = agent.run(request)
    return {"agent": result.agent, "status": result.status, "data": result.data, "message": result.message}


@router.post("/human")
def escalate(req: HumanQuery):
    agent = HumanAgent()
    request = AgentRequest(user_message=req.message, extra={"reason": req.reason or req.message})
    result = agent.run(request)
    return {"agent": result.agent, "status": result.status, "data": result.data, "message": result.message}


@router.post("/coupon")
def query_coupon(req: CouponQuery):
    agent = CouponAgent()
    request = AgentRequest(user_message=req.message, extra={"action": req.action})
    result = agent.run(request)
    return {"agent": result.agent, "status": result.status, "data": result.data, "message": result.message}


@router.post("/faq")
def faq(req: FAQQuery):
    agent = FAQAgent()
    request = AgentRequest(user_message=req.message)
    result = agent.run(request)
    return {"agent": result.agent, "status": result.status, "data": result.data, "message": result.message}


@router.post("/complaint")
def complaint(req: ComplaintQuery):
    agent = ComplaintAgent()
    request = AgentRequest(user_message=req.message, extra={"type": req.type})
    result = agent.run(request)
    return {"agent": result.agent, "status": result.status, "data": result.data, "message": result.message}

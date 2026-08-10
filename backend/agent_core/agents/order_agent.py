"""订单 Agent（干活型）：查订单/物流/催单/修改地址/取消订单，返回结构化参数。

注意：当前未接入真实订单/物流系统（无外部 API/数据库），
数据源为空，所有查询均返回"没有查询结果"提示。
后续接入真实 API 时，只需替换 _query_orders 内部实现即可。
"""

import re

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

# 数据源为空（未接入真实系统）。后续接入 API 后在此填充订单数据。
_MOCK_ORDERS = {}


class OrderAgent(BaseAgent):
    name = "order"
    description = "订单查询/物流/催单/修改地址/取消订单"
    capabilities = ["order", "logistics"]

    def run(self, request: AgentRequest) -> AgentResult:
        action = (request.extra or {}).get("action", "query")
        handlers = {
            "query": self._query,
            "logistics": self._logistics,
            "urge": self._urge,
            "change_address": self._change_address,
            "cancel": self._cancel,
        }
        fn = handlers.get(action, self._query)
        return fn(request)

    def _get_order(self, request):
        order_no = (request.extra or {}).get("order_no")
        if not order_no:
            m = re.search(r"DD\d{6,}", request.user_message)
            order_no = m.group(0) if m else None
        if not order_no:
            return None, AgentResult(agent=self.name, status="error", message="未识别到订单号，请提供订单号（如 DD20260801001）")
        info = _MOCK_ORDERS.get(order_no)
        if not info:
            return None, AgentResult(
                agent=self.name, status="not_found",
                data={"order_no": order_no},
                message=f"未查询到订单 {order_no} 的查询结果，请确认订单号是否正确。",
            )
        return info, None

    def _query(self, request):
        info, err = self._get_order(request)
        if err: return err
        return AgentResult(agent=self.name, status="ok", data=info)

    def _logistics(self, request):
        info, err = self._get_order(request)
        if err: return err
        tracking = info.get("tracking_no")
        if not tracking:
            return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "status": info["status"], "note": "暂无物流信息，订单尚未发货"})
        return AgentResult(agent=self.name, status="not_found", data={"order_no": info["order_no"], "carrier": info.get("carrier", ""), "tracking_no": tracking}, message="未查询到该订单的物流轨迹信息")

    def _urge(self, request):
        info, err = self._get_order(request)
        if err: return err
        if info["status"] != "待发货":
            return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "status": info["status"], "urge": False, "note": "订单非待发货状态，无需催单"})
        return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "status": "待发货", "urge": True, "note": "已为您催单，仓库将优先处理"})

    def _change_address(self, request):
        new_addr = (request.extra or {}).get("new_address", "")
        info, err = self._get_order(request)
        if err: return err
        if info["status"] not in ("待发货",):
            return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "status": info["status"], "changed": False, "note": "订单已发货，无法修改地址"})
        old = info["address"]
        info["address"] = new_addr or old
        return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "old_address": old, "new_address": info["address"], "changed": True})

    def _cancel(self, request):
        info, err = self._get_order(request)
        if err: return err
        if info["status"] not in ("待发货",):
            return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "status": info["status"], "cancelled": False, "note": "订单已发货/签收，无法取消"})
        info["status"] = "已取消"
        return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "cancelled": True, "note": "订单已取消"})

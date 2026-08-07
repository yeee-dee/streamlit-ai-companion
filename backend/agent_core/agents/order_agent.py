"""订单 Agent（干活型）：查订单/物流/催单/修改地址/取消订单，返回结构化参数。"""

import re

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

_MOCK_ORDERS = {
    "DD20260801001": {
        "order_no": "DD20260801001", "status": "已发货",
        "carrier": "顺丰速运", "tracking_no": "SF1234567890",
        "eta": "2026-08-08", "eta_hint": "明天送达",
        "items": ["智能保温杯 ×1", "便携充电宝 ×1"],
        "address": "北京市朝阳区XX路100号",
    },
    "DD20260801002": {
        "order_no": "DD20260801002", "status": "待发货",
        "carrier": "", "tracking_no": "", "eta": "", "eta_hint": "预计后天发出",
        "items": ["降噪耳机 ×1"],
        "address": "上海市浦东新区YY路200号",
    },
    "DD20260801003": {
        "order_no": "DD20260801003", "status": "已签收",
        "carrier": "京东物流", "tracking_no": "JD9876543210",
        "eta": "", "eta_hint": "已签收",
        "items": ["机械键盘 ×1"],
        "address": "深圳市南山区ZZ路300号",
    },
}

_MOCK_LOGISTICS = {
    "SF1234567890": [
        {"time": "2026-08-06 08:00", "desc": "快件已到达北京分拣中心"},
        {"time": "2026-08-07 14:30", "desc": "快件正在派送中，快递员张师傅 138****1234"},
        {"time": "2026-08-08 09:00", "desc": "预计今日送达"},
    ],
    "JD9876543210": [
        {"time": "2026-08-01 10:00", "desc": "快件已揽收"},
        {"time": "2026-08-03 16:00", "desc": "快件已签收"},
    ],
}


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
            return None, AgentResult(agent=self.name, status="error", message="未识别到订单号")
        info = _MOCK_ORDERS.get(order_no)
        if not info:
            return None, AgentResult(agent=self.name, status="not_found", data={"order_no": order_no}, message=f"未找到订单 {order_no}")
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
        traces = _MOCK_LOGISTICS.get(tracking, [])
        return AgentResult(agent=self.name, status="ok", data={"order_no": info["order_no"], "carrier": info["carrier"], "tracking_no": tracking, "traces": traces})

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

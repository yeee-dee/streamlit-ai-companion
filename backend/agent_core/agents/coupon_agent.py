"""优惠券 Agent（干活型）：查账户优惠券/促销活动，返回结构化参数。"""

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

_MOCK_COUPONS = [
    {"id": "C001", "name": "新人满减券", "amount": "满100减20", "expire": "2026-08-31", "status": "可用"},
    {"id": "C002", "name": "会员专享券", "amount": "8折", "expire": "2026-09-15", "status": "可用"},
    {"id": "C003", "name": "限时秒杀券", "amount": "满50减10", "expire": "2026-07-30", "status": "已过期"},
]

_MOCK_PROMOS = [
    {"name": "818大促", "detail": "全场满300减50，部分商品5折起", "period": "2026-08-10 ~ 2026-08-20"},
    {"name": "会员日", "detail": "每月15日会员专享9折", "period": "每月15日"},
]


class CouponAgent(BaseAgent):
    name = "coupon"
    description = "查优惠券与促销活动"
    capabilities = ["coupon", "promotion"]

    def run(self, request: AgentRequest) -> AgentResult:
        action = (request.extra or {}).get("action", "list")
        if action == "promo":
            return AgentResult(agent=self.name, status="ok", data={"promotions": _MOCK_PROMOS})
        available = [c for c in _MOCK_COUPONS if c["status"] == "可用"]
        return AgentResult(agent=self.name, status="ok", data={
            "coupons": _MOCK_COUPONS,
            "available_count": len(available),
        })

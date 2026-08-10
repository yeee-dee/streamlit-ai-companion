"""优惠券 Agent（干活型）：查账户优惠券/促销活动，返回结构化参数。

注意：当前未接入真实优惠券/营销系统（无外部 API/数据库），
数据源为空，查询均返回"没有查询结果"提示。
后续接入真实 API 时，填充 _MOCK_COUPONS / _MOCK_PROMOS 或替换查询逻辑即可。
"""

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

# 数据源为空（未接入真实系统）。后续接入 API 后在此填充数据。
_MOCK_COUPONS = []
_MOCK_PROMOS = []


class CouponAgent(BaseAgent):
    name = "coupon"
    description = "查优惠券与促销活动"
    capabilities = ["coupon", "promotion"]

    def run(self, request: AgentRequest) -> AgentResult:
        action = (request.extra or {}).get("action", "list")
        if action == "promo":
            return self._promos()
        return self._coupons()

    def _coupons(self) -> AgentResult:
        if not _MOCK_COUPONS:
            return AgentResult(
                agent=self.name, status="not_found",
                data={"note": "暂无优惠券记录"},
                message="未查询到优惠券记录，暂无查询结果",
            )
        available = [c for c in _MOCK_COUPONS if c["status"] == "可用"]
        return AgentResult(agent=self.name, status="ok", data={
            "coupons": _MOCK_COUPONS,
            "available_count": len(available),
        })

    def _promos(self) -> AgentResult:
        if not _MOCK_PROMOS:
            return AgentResult(
                agent=self.name, status="not_found",
                data={"note": "暂无进行中的促销活动"},
                message="未查询到促销活动，暂无查询结果",
            )
        return AgentResult(agent=self.name, status="ok", data={"promotions": _MOCK_PROMOS})

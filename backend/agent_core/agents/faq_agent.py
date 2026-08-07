"""FAQ Agent（干活型）：常见问题快速匹配，返回预设答案。"""

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

_FAQS = {
    "退换货政策": "支持7天无理由退换货，需保持商品完好。退货包运费，换货免运费。",
    "发货时间": "下单后48小时内发货，节假日顺延。物流信息可在订单详情查看。",
    "支付方式": "支持微信支付、支付宝、银行卡。暂不支持货到付款。",
    "售后保障": "电子产品享1年质保，其他商品30天内质量问题可换新。",
    "会员权益": "注册即享会员价，消费满1000元升级银卡会员享9.5折。",
    "客服时间": "在线客服 9:00-22:00 全年无休，紧急问题可拨打 400-888-XXXX。",
}

_KEYWORDS = {
    "退换货": "退换货政策",
    "退货": "退换货政策",
    "换货": "退换货政策",
    "退款": "退换货政策",
    "发货": "发货时间",
    "多久到": "发货时间",
    "物流": "发货时间",
    "支付": "支付方式",
    "微信": "支付方式",
    "支付宝": "支付方式",
    "售后": "售后保障",
    "保修": "售后保障",
    "质保": "售后保障",
    "坏了": "售后保障",
    "会员": "会员权益",
    "VIP": "会员权益",
    "客服": "客服时间",
    "电话": "客服时间",
    "几点": "客服时间",
}


class FAQAgent(BaseAgent):
    name = "faq"
    description = "常见问题快速匹配，返回预设答案"
    capabilities = ["faq"]

    def run(self, request: AgentRequest) -> AgentResult:
        msg = request.user_message
        # 关键词匹配
        for kw, topic in _KEYWORDS.items():
            if kw in msg:
                answer = _FAQS.get(topic, "")
                return AgentResult(agent=self.name, status="ok", data={"question": topic, "answer": answer, "source": "FAQ知识库"})
        return AgentResult(agent=self.name, status="not_found", data={"note": "未匹配到FAQ，可转知识库检索或转人工"}, message="未找到匹配的FAQ")

"""FAQ Agent（干活型）：常见问题快速匹配。

注意：当前未接入真实 FAQ 知识库（无外部 API/数据库），
数据源为空，所有匹配均返回"没有查询结果"提示。
后续接入真实 API 时，填充 _FAQS / _KEYWORDS 即可。
"""

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent

# 数据源为空（未接入真实系统）。后续接入 API 后在此填充 FAQ 数据。
_FAQS = {}
_KEYWORDS = {}


class FAQAgent(BaseAgent):
    name = "faq"
    description = "常见问题快速匹配"
    capabilities = ["faq"]

    def run(self, request: AgentRequest) -> AgentResult:
        msg = request.user_message
        # 关键词匹配
        for kw, topic in _KEYWORDS.items():
            if kw in msg:
                answer = _FAQS.get(topic, "")
                return AgentResult(agent=self.name, status="ok", data={"question": topic, "answer": answer, "source": "FAQ知识库"})
        return AgentResult(
            agent=self.name, status="not_found",
            data={"note": "FAQ知识库暂无数据，可转知识库检索或转人工"},
            message="未找到匹配的FAQ，暂无查询结果",
        )
